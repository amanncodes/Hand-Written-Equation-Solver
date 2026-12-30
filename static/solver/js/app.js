const canvas = document.getElementById('drawing-canvas');
const ctx = canvas.getContext('2d');
const strokeWidth = document.getElementById('stroke-width');
const strokeValue = document.getElementById('stroke-value');
const eraserWidth = document.getElementById('eraser-width');
const eraserValue = document.getElementById('eraser-value');
const statusMessage = document.getElementById('status-message');
const canvasStatus = document.getElementById('canvas-status');
const solveButton = document.getElementById('solve-button');
const equationOutput = document.getElementById('equation-output');
const resultOutput = document.getElementById('result-output');
const equationLabel = document.getElementById('equation-label');
const resultLabel = document.getElementById('result-label');
const feedbackCard = document.getElementById('feedback-card');
const symbolReviewList = document.getElementById('symbol-review-list');
const feedbackStatus = document.getElementById('feedback-status');
const feedbackSubmit = document.getElementById('feedback-submit');
const uncertainFirstToggle = document.getElementById('uncertain-first');
const wholeFeedbackCard = document.getElementById('whole-feedback-card');
const equationCorrect = document.getElementById('equation-correct');
const equationIncorrect = document.getElementById('equation-incorrect');
const csrfToken = document.querySelector('#csrf-form input[name="csrfmiddlewaretoken"]').value;
let reviewedImage = null;
let reviewedEquation = '';
let reviewedSymbols = [];
let currentReviewSymbols = [];

let activeTool = 'pen';
let penColor = '#151515';
let drawing = false;
let history = [];
let redoStack = [];

function clearCanvas() {
    ctx.save();
    ctx.globalCompositeOperation = 'source-over';
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.restore();
}

function resetCanvas() {
    clearCanvas();
    history = [];
    redoStack = [];
    canvasStatus.textContent = 'Ready';
    equationOutput.textContent = '—';
    resultOutput.textContent = '—';
    equationLabel.textContent = 'Predicted equation';
    resultLabel.textContent = 'Result';
    feedbackCard.hidden = true;
    wholeFeedbackCard.hidden = true;
    reviewedImage = null;
    setStatus('Canvas reset. Draw a new equation.', 'success');
}

function canvasPoint(event) {
    const rect = canvas.getBoundingClientRect();
    return {
        x: (event.clientX - rect.left) * (canvas.width / rect.width),
        y: (event.clientY - rect.top) * (canvas.height / rect.height),
    };
}

function beginStroke(event) {
    event.preventEvent?.();
    event.preventDefault();
    drawing = true;
    history.push(canvas.toDataURL('image/png'));
    redoStack = [];
    const point = canvasPoint(event);
    ctx.beginPath();
    ctx.moveTo(point.x, point.y);
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    ctx.lineWidth = activeTool === 'eraser' ? Number(eraserWidth.value) : Number(strokeWidth.value);
    ctx.strokeStyle = penColor;
    ctx.globalCompositeOperation = activeTool === 'eraser' ? 'destination-out' : 'source-over';
}

function continueStroke(event) {
    if (!drawing) return;
    event.preventDefault();
    const point = canvasPoint(event);
    ctx.lineTo(point.x, point.y);
    ctx.stroke();
}

function endStroke() {
    if (!drawing) return;
    drawing = false;
    ctx.closePath();
    canvasStatus.textContent = 'Drawing';
}

function restoreState(dataUrl) {
    const image = new Image();
    image.onload = () => {
        ctx.globalCompositeOperation = 'source-over';
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(image, 0, 0);
    };
    image.src = dataUrl;
}

function undo() {
    if (!history.length) return;
    redoStack.push(canvas.toDataURL('image/png'));
    restoreState(history.pop());
    canvasStatus.textContent = 'Undo';
}

function redo() {
    if (!redoStack.length) return;
    history.push(canvas.toDataURL('image/png'));
    restoreState(redoStack.pop());
    canvasStatus.textContent = 'Redo';
}

function setStatus(message, type = '') {
    statusMessage.textContent = message;
    statusMessage.className = type;
}

function setTool(tool) {
    activeTool = tool;
    document.querySelectorAll('[data-tool]').forEach(button => {
        button.classList.toggle('active', button.dataset.tool === tool);
    });
    canvas.style.cursor = tool === 'eraser' ? 'cell' : 'crosshair';
}

document.querySelectorAll('[data-tool]').forEach(button => {
    button.addEventListener('click', () => setTool(button.dataset.tool));
});

document.querySelectorAll('[data-color]').forEach(button => {
    button.addEventListener('click', () => {
        penColor = button.dataset.color;
        document.querySelectorAll('[data-color]').forEach(swatch => swatch.classList.remove('active'));
        button.classList.add('active');
        setTool('pen');
    });
});

strokeWidth.addEventListener('input', () => {
    strokeValue.textContent = `${strokeWidth.value} px`;
});

eraserWidth.addEventListener('input', () => {
    eraserValue.textContent = `${eraserWidth.value} px`;
});

document.querySelectorAll('[data-background]').forEach(button => {
    button.addEventListener('click', () => {
        document.querySelectorAll('[data-background]').forEach(option => option.classList.remove('active'));
        button.classList.add('active');
        canvas.classList.remove('canvas-bg-plain', 'canvas-bg-dots', 'canvas-bg-grid');
        canvas.classList.add(`canvas-bg-${button.dataset.background}`);
        canvasStatus.textContent = `${button.textContent} canvas`;
    });
});

canvas.addEventListener('pointerdown', beginStroke);
canvas.addEventListener('pointermove', continueStroke);
canvas.addEventListener('pointerup', endStroke);
canvas.addEventListener('pointercancel', endStroke);
canvas.addEventListener('pointerleave', endStroke);

document.getElementById('undo-button').addEventListener('click', undo);
document.getElementById('redo-button').addEventListener('click', redo);
document.getElementById('reset-button').addEventListener('click', resetCanvas);

document.addEventListener('keydown', event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault();
        undo();
    }
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'y') {
        event.preventEvent?.();
        event.preventDefault();
        redo();
    }
    if (!event.ctrlKey && !event.metaKey && event.key.toLowerCase() === 'p') setTool('pen');
    if (!event.ctrlKey && !event.metaKey && event.key.toLowerCase() === 'e') setTool('eraser');
});

solveButton.addEventListener('click', async () => {
    solveButton.disabled = true;
    setStatus('Recognizing symbols...');
    canvasStatus.textContent = 'Processing';
    try {
        const response = await fetch('/solve/', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRFToken': csrfToken,
            },
            body: JSON.stringify({ image: createSolveImage() }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Prediction failed.');
        reviewedImage = createSolveImage();
        reviewedEquation = data.equation.replaceAll('×', '*').replaceAll('÷', '/');
        reviewedSymbols = data.symbols;
        equationLabel.textContent = 'Predicted equation';
        resultLabel.textContent = 'Result';
        equationOutput.textContent = data.equation;
        resultOutput.textContent = data.result === null ? 'Unable to solve' : data.result;
        renderSymbolReview(data.symbols);
        wholeFeedbackCard.hidden = false;
        canvasStatus.textContent = 'Solved';
        setStatus('Equation solved.', 'success');
    } catch (error) {
        equationOutput.textContent = '—';
        resultOutput.textContent = '—';
        canvasStatus.textContent = 'Error';
        setStatus(error.message, 'error');
    } finally {
        solveButton.disabled = false;
    }
});

feedbackSubmit.addEventListener('click', async () => {
    if (!reviewedImage) return;
    feedbackSubmit.disabled = true;
    feedbackStatus.textContent = 'Saving your review...';
    try {
        const labels = [...symbolReviewList.querySelectorAll('select')].map(select => select.value);
        const correctedEquation = labels.join('');
        const response = await fetch('/feedback/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify({
                image: reviewedImage,
                labels,
                whole_equation_correct: false,
                original_equation: reviewedEquation,
                corrected_equation: correctedEquation,
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not save review.');
        equationOutput.textContent = data.corrected_equation;
        resultOutput.textContent = data.corrected_result;
        equationLabel.textContent = 'Corrected equation';
        resultLabel.textContent = 'Corrected result';
        feedbackStatus.textContent = `Thanks. ${data.saved} reviewed symbols saved.`;
        feedbackStatus.className = 'feedback-status success';
        feedbackSubmit.textContent = 'Review saved';
        setStatus(data.retraining_started ? 'Retraining started after five accepted samples.' : 'Review accepted.', 'success');
    } catch (error) {
        feedbackStatus.textContent = error.message;
        feedbackStatus.className = 'feedback-status error';
        feedbackSubmit.disabled = false;
    }
});

equationCorrect.addEventListener('click', async () => {
    if (!reviewedImage) return;
    equationCorrect.disabled = true;
    equationIncorrect.disabled = true;
    try {
        const labels = reviewedSymbols.map(symbol => symbol.label);
        const response = await fetch('/feedback/', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
            body: JSON.stringify({
                image: reviewedImage,
                labels,
                whole_equation_correct: true,
                original_equation: reviewedEquation,
                corrected_equation: reviewedEquation,
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Could not save confirmation.');
        wholeFeedbackCard.hidden = true;
        feedbackCard.hidden = true;
        setStatus(`Equation confirmed. ${data.saved} symbol samples accepted.`, 'success');
    } catch (error) {
        setStatus(error.message, 'error');
    } finally {
        equationCorrect.disabled = false;
        equationIncorrect.disabled = false;
    }
});

equationIncorrect.addEventListener('click', () => {
    wholeFeedbackCard.hidden = true;
    feedbackCard.hidden = false;
    feedbackStatus.textContent = 'Correct each wrong symbol, then submit the review.';
});

function renderSymbolReview(symbols) {
    const classes = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9', '+', '/', '*', '-'];
    currentReviewSymbols = symbols;
    symbolReviewList.replaceChildren();
    const orderedSymbols = uncertainFirstToggle.checked
        ? symbols.map((symbol, index) => ({ symbol, index }))
            .sort((a, b) => a.symbol.confidence - b.symbol.confidence)
        : symbols.map((symbol, index) => ({ symbol, index }));
    orderedSymbols.forEach(({ symbol, index }) => {
        const row = document.createElement('label');
        row.className = 'symbol-review';
        if (symbol.confidence < .7) row.classList.add('low-confidence');
        const number = document.createElement('span');
        number.className = 'symbol-number';
        number.textContent = `${index + 1}`;
        const detail = document.createElement('span');
        detail.className = 'symbol-prediction';
        detail.textContent = `Model read ${symbol.label} · ${Math.round(symbol.confidence * 100)}% confidence`;
        if (symbol.confidence < .7) detail.textContent += ' · Low confidence · confirm';
        const select = document.createElement('select');
        select.setAttribute('aria-label', `Correct label for symbol ${index + 1}`);
        classes.forEach(label => {
            const option = document.createElement('option');
            option.value = label;
            option.textContent = label === '*' ? '×' : label === '/' ? '÷' : label;
            option.selected = label === symbol.label;
            select.append(option);
    });
        row.append(number, detail, select);
        symbolReviewList.append(row);
    });
    feedbackCard.hidden = true;
    feedbackStatus.textContent = '';
    feedbackStatus.className = 'feedback-status';
    feedbackSubmit.disabled = false;
    feedbackSubmit.textContent = 'Submit review';
}

uncertainFirstToggle.addEventListener('change', () => {
    renderSymbolReview(currentReviewSymbols);
});

clearCanvas();

function createSolveImage() {
    const exportCanvas = document.createElement('canvas');
    exportCanvas.width = canvas.width;
    exportCanvas.height = canvas.height;
    const exportContext = exportCanvas.getContext('2d');
    exportContext.fillStyle = '#ffffff';
    exportContext.fillRect(0, 0, exportCanvas.width, exportCanvas.height);
    exportContext.drawImage(canvas, 0, 0);
    return exportCanvas.toDataURL('image/png');
}
