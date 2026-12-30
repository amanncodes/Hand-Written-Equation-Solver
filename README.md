# Handwritten Equation Solver

A Django web application that recognizes handwritten digits and mathematical operators, builds an equation, and calculates the result.

The current application uses a Convolutional Neural Network (CNN) to recognize individual symbols drawn on a canvas. Django serves the interface and solve endpoint, OpenCV separates the drawing into symbols, the CNN classifies each symbol, and Python evaluates the resulting equation.

Repository:

<https://github.com/amanncodes/Hand-Written-Equation-Solver>

## Features

- Draw equations directly on a browser canvas
- Adjust the drawing stroke width
- Recognize digits `0`–`9`
- Recognize `+`, `-`, `*`, and `/`
- Display the predicted equation
- Calculate the equation result
- Review each recognized symbol and submit corrections
- Confirm the whole equation or correct each symbol
- Store accepted feedback for automatic retraining
- Retrain a candidate CNN after every five accepted symbol samples
- Promote a candidate only when validation safeguards pass
- Reload the active CNN automatically after promotion
- View live overall equation and per-symbol learning graphs
- Use a trained CNN model for symbol recognition
- Include a local training script for CNN and RNN experiments

## Current Workflow

1. The user draws an equation on the Django canvas.
2. The browser sends the canvas image to `/solve/`.
3. `predict.py` reads the image in grayscale.
4. OpenCV applies binary thresholding and finds contours.
5. Contours are sorted from left to right.
6. Every contour is cropped, padded, resized to 32×32, and normalized.
7. The CNN predicts one of 14 classes for every symbol.
8. The predicted labels are joined into an equation string.
9. Python evaluates the equation and the result is displayed.

## Supported Classes

The model contains 14 output classes:

```text
0 1 2 3 4 5 6 7 8 9 + / * -
```

The current app does not support:

- `=` signs
- parentheses
- decimal points
- variables
- powers
- square roots
- fractions written vertically
- trigonometric or logarithmic functions
- multiple-line equations

## Project Files

| File | Purpose |
|---|---|
| `manage.py` | Django project entry point |
| `equation_solver/` | Django project settings and URL configuration |
| `solver/` | Django solve view and app configuration |
| `templates/solver/index.html` | Polished Django drawing interface |
| `static/solver/css/app.css` | Responsive interface styling |
| `static/solver/js/app.js` | Canvas tools, undo/redo, reset, eraser, and solve request |
| `app.py` | Legacy Streamlit drawing interface |
| `predict.py` | Image preprocessing, CNN prediction, equation creation, and evaluation |
| `train_model.py` | Local CNN/RNN training script |
| `cnn_model.h5` | Trained CNN used by the Streamlit app |
| `rnn_model.h5` | Trained RNN experiment model; not used by the app |
| `Notebook.ipynb` | Original Colab-oriented training notebook |
| `cnn_training_graph.png` | CNN training accuracy/loss graph |
| `rnn_training_graph.png` | RNN training accuracy/loss graph |
| `templates/solver/dashboard.html` | Live learning dashboard |
| `solver/retraining.py` | Background candidate training and promotion |
| `solver/models.py` | Feedback, retraining, and learning event records |
| `requirements.txt` | Python dependencies |
| `logo.png` | Application logo and browser icon |

## Model Training

The local training script uses:

- the new handwritten digit dataset in `handwritten_digits/0` through `handwritten_digits/9`
- the existing operator dataset in `data/dataset/add`, `sub`, `mul`, and `div`
- 32×32 grayscale images
- pixel normalization from `0–255` to `0–1`
- an 80/20 train/test split
- 30 training epochs
- Adam optimizer
- sparse categorical crossentropy loss

The training script trains:

- a 14-class CNN
- a 14-class RNN
- both models with live accuracy/loss graph windows
- both models with saved graph images

The RNN is a separate experiment model. The Django app currently loads only `cnn_model.h5`.

## Training Results

The latest local training run used 23,851 images.

### CNN

- Validation accuracy: **98.30%**
- Model file: `cnn_model.h5`

![CNN training graph](cnn_training_graph.png)

### RNN

- Validation accuracy: **83.36%**
- Model file: `rnn_model.h5`
- Not used by the Streamlit application

![RNN training graph](rnn_training_graph.png)

The validation accuracy is a dataset-level measure. Real handwritten input may still be recognized incorrectly because handwriting style, stroke thickness, spacing, position, and symbol size can vary.

## Feedback Learning Loop

After each solve, the interface asks whether the whole equation was correct.

- **Yes, correct** accepts the recognized symbols as confirmed examples.
- **No, correct symbols** opens per-symbol correction controls.
- Low-confidence symbols are shown first for active-learning review.
- Accepted feedback stores the symbol crop, original label, corrected label, confidence, model version, and timestamp.
- Whole-equation feedback stores the original equation, corrected equation, correctness status, and model version.

After five accepted symbol samples:

1. A background retraining thread starts.
2. The current CNN remains active.
3. A candidate CNN is fine-tuned on the base dataset plus accepted feedback.
4. The candidate is evaluated on fixed validation data and accepted feedback.
5. The candidate replaces the active model only if validation does not degrade and feedback accuracy does not decrease.
6. The previous model is copied to `cnn_previous.h5`.
7. The next solve request detects the model file change and reloads the CNN automatically.

The current implementation uses replay-based continual learning: the candidate trains on the existing base dataset plus accepted feedback, which reduces catastrophic forgetting.

Apply the feedback table migration before using the feedback form:

```powershell
python manage.py migrate
```

For a stronger production loop, add duplicate/spam controls, an admin review queue, per-user rate limits, class-balance reporting, and a held-out evaluation set.

## Learning Dashboard

Open:

```text
http://127.0.0.1:8000/learning-dashboard/
```

The dashboard polls every ten seconds and displays:

- cumulative overall equation accuracy
- per-symbol accuracy for all 14 classes
- accepted feedback count
- corrections until the next retraining cycle
- active model version
- retraining status and history
- confusion pairs such as actual `1` → predicted `7`

The dashboard updates after accepted feedback and retraining events without requiring a page reload.

## Local Setup

Create and activate a Python 3.11 virtual environment:

```powershell
python -m venv .venv
& '.\.venv\Scripts\Activate.ps1'
```

Install dependencies:

```powershell
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
```

Run the Django development server:

```powershell
python manage.py runserver
```

Open:

```text
http://127.0.0.1:8000
```

## Training Locally

The `handwritten_digits` folder must contain digit folders `0` through `9`. The existing operator dataset must contain:

```text
data/dataset/add
data/dataset/sub
data/dataset/mul
data/dataset/div
```

Run:

```powershell
python train_model.py
```

The script:

1. Loads new digit images and existing operator images
2. Shuffles and labels the dataset
3. Creates an 80/20 train/test split
4. Trains the CNN
5. Opens a live CNN accuracy/loss graph
6. Saves `cnn_model.h5`
7. Trains the RNN
8. Opens a live RNN accuracy/loss graph
9. Saves `rnn_model.h5`
10. Saves `cnn_training_graph.png` and `rnn_training_graph.png`

Close each graph window after that model finishes so the script can continue.

## Important Limitations

### Equation Recognition

The app recognizes symbols from left to right. It assumes the equation is on one horizontal line with enough spacing between symbols.

### Contour Extraction

OpenCV finds contours around the drawing. A handwritten character may create:

- multiple contours
- joined contours
- disconnected parts
- extra contours from handwriting artifacts

These cases can cause incorrect symbol separation.

### Equals Signs

`=` is not supported. Drawing `=` can cause the model to interpret its horizontal strokes as `/` and `-`, producing an invalid equation.

### Expression Evaluation

The app uses Python `eval()` to calculate the equation. Invalid equations, division by zero, and malformed operator placement can raise errors.

### Model Availability

The app requires `cnn_model.h5` in the project root. If it is deleted or moved, `predict.py` cannot load the model.

## Dataset Sources

The original operator/digit dataset and Kaggle source references are listed in the original notebook and README history:

- Cainvas direct dataset URL
- Kaggle handwritten math symbols dataset

The new digit dataset was extracted from `handwrittendigitsdataset.zip` into `handwritten_digits/0` through `handwritten_digits/9`.

## GitHub

Repository:

<https://github.com/amanncodes/Hand-Written-Equation-Solver>
