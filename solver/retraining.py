import os
import random
import shutil
import threading

import cv2
import numpy as np
from django.utils import timezone
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from tensorflow.keras.models import load_model

from solver.models import LearningEvent, RetrainingRun, SymbolFeedback


BASE_DIGIT_DIR = 'handwritten_digits'
BASE_OPERATOR_DIR = os.path.join('data', 'dataset')
MODEL_PATH = os.path.abspath('cnn_model.h5')
CANDIDATE_PATH = os.path.abspath('cnn_candidate.h5')
PREVIOUS_PATH = os.path.abspath('cnn_previous.h5')
OPERATORS = ['add', 'sub', 'mul', 'div']
LABEL_MAP = {'add': '+', 'sub': '-', 'mul': '*', 'div': '/'}
LABEL_TO_INDEX = {
    '0': 0, '1': 1, '2': 2, '3': 3, '4': 4,
    '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
    '+': 10, '/': 11, '*': 12, '-': 13,
}


def load_base_dataset():
    images = []
    labels = []
    for digit in range(10):
        folder = os.path.join(BASE_DIGIT_DIR, str(digit))
        for filename in os.listdir(folder):
            image = cv2.imread(os.path.join(folder, filename), cv2.IMREAD_GRAYSCALE)
            if image is not None:
                images.append(cv2.resize(image, (32, 32)))
                labels.append(str(digit))
    for folder in OPERATORS:
        folder = os.path.join(BASE_OPERATOR_DIR, folder)
        for filename in os.listdir(folder):
            image = cv2.imread(os.path.join(folder, filename), cv2.IMREAD_GRAYSCALE)
            if image is not None:
                images.append(cv2.resize(image, (32, 32)))
                labels.append(LABEL_MAP[os.path.basename(folder)])
    return np.asarray(images), np.asarray([LABEL_TO_INDEX[label] for label in labels])


def feedback_dataset():
    images = []
    labels = []
    rows = list(SymbolFeedback.objects.filter(accepted=True).order_by('created_at'))
    for row in rows:
        image_array = np.frombuffer(bytes(row.image), dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_GRAYSCALE)
        if image is not None:
            images.append(cv2.resize(image, (32, 32)))
            labels.append(row.corrected_label)
    if not images:
        return np.asarray([]), np.asarray([])
    return np.asarray(images), np.asarray([LABEL_TO_INDEX[label] for label in labels])


def build_feedback_validation():
    rows = list(SymbolFeedback.objects.filter(accepted=True).order_by('created_at'))
    images = []
    labels = []
    for row in rows:
        image_array = np.frombuffer(bytes(row.image), dtype=np.uint8)
        image = cv2.imdecode(image_array, cv2.IMREAD_GRAYSCALE)
        if image is not None:
            images.append(cv2.resize(image, (32, 32)))
            labels.append(row.corrected_label)
    if not images:
        return np.asarray([]), np.asarray([])
    return (
        np.asarray(images).astype('float32') / 255.0,
        np.asarray([LABEL_TO_INDEX[label] for label in labels]),
    )


def run_retraining_cycle(cycle):
    run = RetrainingRun.objects.create(cycle=cycle, status='running')
    try:
        base_images, base_labels = load_base_dataset()
        base_images = base_images.astype('float32') / 255.0
        base_images = np.expand_dims(base_images, axis=-1)
        _, x_test, _, y_test = train_test_split(
            base_images, base_labels, test_size=.2, random_state=42
        )

        feedback_images, feedback_labels = feedback_dataset()
        if feedback_images.size:
            feedback_images = feedback_images.astype('float32') / 255.0
            feedback_images = np.expand_dims(feedback_images, axis=-1)
            combined_images = np.concatenate([base_images, feedback_images])
            combined_labels = np.concatenate([base_labels, feedback_labels])
        else:
            combined_images = base_images
            combined_labels = base_labels

        current = load_model(MODEL_PATH)
        current_accuracy = float(current.evaluate(x_test, y_test, verbose=0)[1])
        candidate = load_model(MODEL_PATH)
        candidate.compile(optimizer='adam', loss='sparse_categorical_crossentropy', metrics=['acc'])
        candidate.fit(
            combined_images,
            combined_labels,
            epochs=5,
            batch_size=64,
            validation_data=(x_test, y_test),
            verbose=1,
        )
        candidate.save(CANDIDATE_PATH)
        candidate_accuracy = float(candidate.evaluate(x_test, y_test, verbose=0)[1])

        feedback_x, feedback_y = build_feedback_validation()
        feedback_x = np.expand_dims(feedback_x, axis=-1)
        current_feedback = float(current.evaluate(feedback_x, feedback_y, verbose=0)[1]) if feedback_x.size else 0.0
        candidate_feedback = float(candidate.evaluate(feedback_x, feedback_y, verbose=0)[1]) if feedback_x.size else 0.0

        promote = candidate_accuracy >= current_accuracy - .005 and candidate_feedback >= current_feedback
        if promote:
            shutil.copy2(MODEL_PATH, PREVIOUS_PATH)
            os.replace(CANDIDATE_PATH, MODEL_PATH)
            run.promoted = True
            run.status = 'promoted'
            run.message = 'Candidate met validation safeguards and replaced the active CNN.'
        else:
            run.status = 'rejected'
            run.message = 'Candidate did not meet validation safeguards.'

        run.current_accuracy = current_accuracy
        run.candidate_accuracy = candidate_accuracy
        run.feedback_accuracy = current_feedback
        run.candidate_feedback_accuracy = candidate_feedback
        run.completed_at = timezone.now()
        run.save()
        LearningEvent.objects.create(
            event_type='retraining',
            model_version=str(int(os.path.getmtime(MODEL_PATH) * 1000)),
            details={
                'cycle': cycle,
                'promoted': run.promoted,
                'current_accuracy': current_accuracy,
                'candidate_accuracy': candidate_accuracy,
                'feedback_accuracy': current_feedback,
                'candidate_feedback_accuracy': candidate_feedback,
            },
        )
    except Exception as error:
        run.status = 'failed'
        run.message = str(error)
        run.completed_at = timezone.now()
        run.save()
        LearningEvent.objects.create(
            event_type='retraining_failed',
            details={'cycle': cycle, 'error': str(error)},
        )
    finally:
        try:
            from solver import views
            views.retrain_running = False
        except Exception:
            pass
