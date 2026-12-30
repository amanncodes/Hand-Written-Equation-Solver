import cv2
import numpy as np
import os
from tensorflow.keras.models import load_model
import streamlit as st

LABELS = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '+', '/', '*', '-']
labels = dict(enumerate(LABELS))
MODEL_PATH = os.path.abspath('cnn_model.h5')
model = None
model_mtime = None
model_version = ''


def current_model():
    global model, model_mtime, model_version
    mtime = os.path.getmtime(MODEL_PATH)
    if model is None or mtime != model_mtime:
        model = load_model(MODEL_PATH)
        model_mtime = mtime
        model_version = str(int(mtime * 1000))
    return model


def recognize(image_path):
    """Return ordered per-symbol predictions and the exact normalized crops."""
    image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError('Could not read the drawing image.')

    _, binary_image = cv2.threshold(image, 128, 255, cv2.THRESH_BINARY_INV)
    contours, _ = cv2.findContours(binary_image, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    contours = sorted(contours, key=lambda contour: cv2.boundingRect(contour)[0])
    if not contours:
        raise ValueError('No symbols were found. Draw an equation first.')

    crops = []
    padding = 10
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        crop = image[max(0, y-padding):min(image.shape[0], y+h+padding),
                     max(0, x-padding):min(image.shape[1], x+w+padding)]
        crops.append(cv2.resize(crop, (32, 32)))

    batch = np.expand_dims(np.asarray(crops, dtype='float32') / 255.0, axis=-1)
    probabilities = current_model().predict(batch, verbose=0)
    symbols = []
    for crop, scores in zip(crops, probabilities):
        index = int(np.argmax(scores))
        symbols.append({
            'label': labels[index],
            'confidence': float(scores[index]),
            'image': crop,
        })
    return symbols


def predict(image_path, show_image=True):
    symbols = recognize(image_path)
    equation = ''.join(symbol['label'] for symbol in symbols)
    if show_image:
        image = cv2.imread(str(image_path), cv2.IMREAD_GRAYSCALE)
        st.image(image, caption=f'Recognized: {equation}')
    return equation.replace('*', 'x'), eval(equation)


def get_model_version():
    current_model()
    return model_version
