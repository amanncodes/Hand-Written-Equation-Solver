import base64
import binascii
import json
import os
import tempfile
import threading

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from predict import LABELS, get_model_version, recognize
from solver.models import EquationFeedback, LearningEvent, RetrainingRun, SymbolFeedback

RETRAIN_THRESHOLD = 5
retrain_lock = threading.Lock()
retrain_running = False


def index(request):
    return render(request, 'solver/index.html')


def decode_drawing(payload):
    image_data = payload.get('image')
    if not isinstance(image_data, str) or ',' not in image_data:
        raise ValueError('No drawing was received.')
    _, encoded_image = image_data.split(',', 1)
    return base64.b64decode(encoded_image, validate=True)


def recognize_bytes(image_bytes):
    with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as image_file:
        image_file.write(image_bytes)
        image_path = image_file.name
    try:
        return recognize(image_path)
    finally:
        os.unlink(image_path)


@require_POST
def solve(request):
    try:
        payload = json.loads(request.body)
        symbols = recognize_bytes(decode_drawing(payload))
        equation = ''.join(symbol['label'] for symbol in symbols)
        try:
            result = eval(equation, {'__builtins__': {}}, {})
        except (SyntaxError, ValueError, TypeError, NameError, ZeroDivisionError):
            result = None
        model_version = get_model_version()
        return JsonResponse({
            'equation': equation.replace('*', '×'),
            'result': result,
            'symbols': [
                {'label': symbol['label'], 'confidence': round(symbol['confidence'], 4)}
                for symbol in symbols
            ],
            'model_version': model_version,
        })
    except (json.JSONDecodeError, binascii.Error):
        return JsonResponse({'error': 'The drawing request was not valid.'}, status=400)
    except ValueError as error:
        return JsonResponse({'error': str(error)}, status=400)
    except Exception as error:
        return JsonResponse({'error': f'Prediction failed: {error}'}, status=500)


@require_POST
def submit_feedback(request):
    try:
        payload = json.loads(request.body)
        image_bytes = decode_drawing(payload)
        corrected = payload.get('labels')
        whole_correct = payload.get('whole_equation_correct')
        original_equation = payload.get('original_equation', '')
        corrected_equation = payload.get('corrected_equation', '')
        if not isinstance(corrected, list):
            return JsonResponse({'error': 'Please review each recognized symbol.'}, status=400)

        symbols = recognize_bytes(image_bytes)
        if len(corrected) != len(symbols) or not all(label in LABELS for label in corrected):
            return JsonResponse({'error': 'The symbol feedback did not match this drawing.'}, status=400)

        model_version = get_model_version()
        whole_correct = bool(payload.get('whole_equation_correct'))
        equation_to_solve = corrected_equation if not whole_correct else original_equation
        try:
            corrected_result = eval(equation_to_solve, {'__builtins__': {}}, {})
        except ZeroDivisionError:
            return JsonResponse({'error': 'Division by zero is not supported.'}, status=400)
        except (SyntaxError, ValueError, TypeError, NameError):
            return JsonResponse(
                {'error': 'The corrected equation is not valid. Check the symbol labels and operator order.'},
                status=400,
            )
        records = [
            SymbolFeedback(
                image=cv2_png_bytes(symbol['image']),
                predicted_label=symbol['label'],
                corrected_label=label,
                confidence=symbol['confidence'],
                model_version=model_version,
                accepted=True,
            )
            for symbol, label in zip(symbols, corrected)
        ]
        SymbolFeedback.objects.bulk_create(records)
        EquationFeedback.objects.create(
            original_equation=original_equation,
            corrected_equation=corrected_equation or original_equation,
            whole_equation_correct=whole_correct,
            model_version=model_version,
            accepted=True,
        )
        trigger_retraining_if_ready()
        return JsonResponse({
            'saved': len(records),
            'retraining_started': retraining_status(),
            'corrected_equation': equation_to_solve.replace('*', '×').replace('/', '÷'),
            'corrected_result': corrected_result,
        })
    except (json.JSONDecodeError, binascii.Error):
        return JsonResponse({'error': 'The drawing request was not valid.'}, status=400)
    except ValueError as error:
        return JsonResponse({'error': str(error)}, status=400)


def cv2_png_bytes(image):
    import cv2
    success, encoded = cv2.imencode('.png', image)
    if not success:
        raise ValueError('Could not save the reviewed symbol.')
    return encoded.tobytes()


def retraining_status():
    return retrain_running


def trigger_retraining_if_ready():
    global retrain_running
    accepted_count = SymbolFeedback.objects.filter(accepted=True).count()
    if accepted_count < RETRAIN_THRESHOLD or accepted_count % RETRAIN_THRESHOLD:
        return
    with retrain_lock:
        if retrain_running:
            return
        retrain_running = True
    from solver.retraining import run_retraining_cycle
    thread = threading.Thread(
        target=run_retraining_cycle,
        args=(accepted_count // RETRAIN_THRESHOLD,),
        daemon=True,
    )
    thread.start()


def learning_dashboard(request):
    return render(request, 'solver/dashboard.html')


def learning_data(request):
    equations = EquationFeedback.objects.filter(accepted=True).order_by('created_at')
    equation_points = []
    correct_count = 0
    for index, row in enumerate(equations, 1):
        correct_count += int(row.whole_equation_correct)
        equation_points.append({
            'submission': index,
            'accuracy': round(correct_count / index * 100, 2),
        })

    symbol_rows = SymbolFeedback.objects.filter(accepted=True).order_by('created_at')
    symbol_accuracy = {}
    symbol_counts = {}
    confusion = {}
    for row in symbol_rows:
        label = row.corrected_label
        symbol_counts[label] = symbol_counts.get(label, 0) + 1
        symbol_accuracy[label] = symbol_accuracy.get(label, 0) + int(row.predicted_label == row.corrected_label)
        key = f'{row.corrected_label}>{row.predicted_label}'
        confusion[key] = confusion.get(key, 0) + 1

    per_symbol = []
    for label in LABELS:
        count = symbol_counts.get(label, 0)
        correct = symbol_accuracy.get(label, 0)
        per_symbol.append({
            'label': label,
            'accuracy': round(correct / count * 100, 2) if count else 0,
            'count': count,
        })

    runs = RetrainingRun.objects.order_by('-started_at')[:10]
    events = LearningEvent.objects.order_by('-created_at')[:20]
    return JsonResponse({
        'equation_points': equation_points,
        'per_symbol': per_symbol,
        'confusion': confusion,
        'accepted_symbols': symbol_rows.count(),
        'accepted_equations': equations.count(),
        'model_version': get_model_version(),
        'corrections_until_retrain': RETRAIN_THRESHOLD - (symbol_rows.count() % RETRAIN_THRESHOLD),
        'retraining_running': retrain_running,
        'runs': [
            {
                'cycle': run.cycle,
                'status': run.status,
                'promoted': run.promoted,
                'current_accuracy': run.current_accuracy,
                'candidate_accuracy': run.candidate_accuracy,
                'message': run.message,
            }
            for run in runs
        ],
        'events': [
            {'event_type': event.event_type, 'details': event.details, 'created_at': event.created_at.isoformat()}
            for event in events
        ],
    })
