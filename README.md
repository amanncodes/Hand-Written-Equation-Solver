# Handwritten Equation Solver

A local Django application that recognizes handwritten digits and operators, solves equations, stores feedback, and automatically retrains the CNN after accepted feedback.

## Run It Locally

Use Windows PowerShell and Python 3.11.

```powershell
Set-Location 'E:\Hand-Written-Equation-Solver'

python -m venv .venv
Set-ExecutionPolicy -Scope Process Bypass
& '.\.venv\Scripts\Activate.ps1'

python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py runserver 127.0.0.1:8000 --noreload
```

Keep that terminal open. Then visit:

```text
http://127.0.0.1:8000
http://127.0.0.1:8000/learning-dashboard/
```

If the virtual environment already exists, skip creation and installation:

```powershell
Set-Location 'E:\Hand-Written-Equation-Solver'
Set-ExecutionPolicy -Scope Process Bypass
& '.\.venv\Scripts\Activate.ps1'
python manage.py migrate
python manage.py check
python manage.py runserver 127.0.0.1:8000 --noreload
```

Stop the server with `Ctrl+C`.

## Test The Self-Training Loop

1. Open `http://127.0.0.1:8000`.
2. Draw a simple equation with separated symbols, such as `2+2`.
3. Click **Solve**.
4. Confirm the equation or review/correct each symbol.
5. Submit feedback.
6. Repeat until the dashboard shows five accepted symbol samples.
7. Open `http://127.0.0.1:8000/learning-dashboard/`.
8. Confirm the accepted-symbol count, corrections until retraining, retraining status, and retraining history.

The app starts a background retraining cycle after every five accepted symbol samples. It trains a candidate CNN on the base dataset plus accepted feedback, validates the candidate, and promotes it only when validation safeguards pass. The previous CNN is copied to `cnn_previous.h5`. The active CNN reloads automatically after promotion.

## Screenshots

![Solved 5+3 equation showing predicted equation 5+3 and result 8](docs/screenshots/solved-equation.png)

**Solved equation:** A `5+3` drawing is recognized as `5+3`, produces the result `8`, and prompts the user to confirm the whole equation for learning.

![Django equation solver workspace with drawing canvas and tools](docs/screenshots/django-workspace.png)

**Django workspace:** The local web interface provides the drawing canvas, pen/eraser controls, canvas modes, undo/redo/reset tools, solve button, and learning-dashboard link.

![Per-symbol review with low-confidence symbols and submit review button](docs/screenshots/symbol-review.png)

**Per-symbol review:** Low-confidence symbols are shown first so the user can correct labels before submitting feedback and triggering the automatic retraining loop.

## Required Local Files

The application expects these files/folders to exist:

```text
cnn_model.h5
cnn_previous.h5
db.sqlite3
handwritten_digits/0 through handwritten_digits/9
data/dataset/add
data/dataset/sub
data/dataset/mul
data/dataset/div
```

`cnn_model.h5` is the active model. `cnn_previous.h5` is the rollback model. The database and dataset folders are ignored by Git, so keep them in your local workspace.

## Useful Commands

Run Django checks and tests:

```powershell
python manage.py check
python manage.py migrate --plan
python manage.py test
```

Run on another port:

```powershell
python manage.py runserver 127.0.0.1:8001 --noreload
```

Run the standalone local training script:

```powershell
python train_model.py
```

## Supported Symbols

The CNN supports:

```text
0 1 2 3 4 5 6 7 8 9 + - * /
```

Draw one horizontal equation with enough spacing between symbols. The app does not support `=`, parentheses, decimal points, variables, powers, roots, trigonometric functions, or vertical fractions.
