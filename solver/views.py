import base64
import json
import os

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from predict import predict


def index(request):
    return render(request, 'solver/index.html')


@require_POST
def solve(request):
    try:
        payload = json.loads(request.body)
        image_data = payload.get('image')
        if not image_data or ',' not in image_data:
            return JsonResponse({'error': 'No drawing was received.'}, status=400)

        _, encoded_image = image_data.split(',', 1)
        decoded_image = base64.b64decode(encoded_image)
        image_path = os.path.join('temp', 'django_solve.png')
        os.makedirs(os.path.dirname(image_path), exist_ok=True)
        with open(image_path, 'wb') as image_file:
            image_file.write(decoded_image)

        equation, result = predict(image_path, show_image=False)
        return JsonResponse({'equation': equation, 'result': result})
    except json.JSONDecodeError:
        return JsonResponse({'error': 'The request was not valid JSON.'}, status=400)
    except (SyntaxError, ValueError, TypeError, NameError):
        return JsonResponse(
            {'error': 'The drawing did not form a valid equation. Leave spaces between symbols and omit "=".'},
            status=400,
        )
    except ZeroDivisionError:
        return JsonResponse({'error': 'Division by zero is not supported.'}, status=400)
    except Exception as error:
        return JsonResponse({'error': f'Prediction failed: {error}'}, status=500)
