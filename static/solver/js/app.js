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
const csrfToken = document.querySelector('#csrf-form input[name="csrfmiddlewaretoken"]').value;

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
        equationOutput.textContent = data.equation;
        resultOutput.textContent = data.result;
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
