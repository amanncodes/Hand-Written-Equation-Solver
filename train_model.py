import os
import random

import cv2
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from tensorflow.keras.callbacks import Callback
from tensorflow.keras.layers import Conv2D, Dense, Dropout, Flatten, MaxPooling2D, SimpleRNN
from tensorflow.keras.models import Sequential

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
except Exception:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt


DIGIT_DIR = "handwritten_digits"
OPERATOR_DIR = os.path.join("data", "dataset")
CNN_MODEL_PATH = "cnn_model.h5"
RNN_MODEL_PATH = "rnn_model.h5"
FOLDERS = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "add", "sub", "mul", "div"]
OPERATOR_FOLDERS = ["add", "sub", "mul", "div"]


class LiveTrainingGraph(Callback):
    def __init__(self, model_name):
        super().__init__()
        self.model_name = model_name
        self.epochs = []
        self.train_accuracy = []
        self.validation_accuracy = []
        self.train_loss = []
        self.validation_loss = []
        self.figure = None
        self.axes = None

    def on_train_begin(self, logs=None):
        plt.ion()
        self.figure, self.axes = plt.subplots(1, 2, figsize=(12, 4))
        self.figure.canvas.manager.set_window_title(f"{self.model_name} Training")
        self.figure.suptitle(f"{self.model_name} Training Progress")
        self.figure.show()
        self.figure.canvas.draw_idle()
        self.figure.canvas.flush_events()
        plt.pause(0.01)

    def on_epoch_end(self, epoch, logs=None):
        logs = logs or {}
        self.epochs.append(epoch + 1)
        self.train_accuracy.append(logs.get("acc"))
        self.validation_accuracy.append(logs.get("val_acc"))
        self.train_loss.append(logs.get("loss"))
        self.validation_loss.append(logs.get("val_loss"))

        self.axes[0].clear()
        self.axes[0].plot(self.epochs, self.train_accuracy, label="Training")
        self.axes[0].plot(self.epochs, self.validation_accuracy, label="Validation")
        self.axes[0].set_title("Accuracy")
        self.axes[0].set_xlabel("Epoch")
        self.axes[0].set_ylabel("Accuracy")
        self.axes[0].legend()
        self.axes[0].grid(True)

        self.axes[1].clear()
        self.axes[1].plot(self.epochs, self.train_loss, label="Training")
        self.axes[1].plot(self.epochs, self.validation_loss, label="Validation")
        self.axes[1].set_title("Loss")
        self.axes[1].set_xlabel("Epoch")
        self.axes[1].set_ylabel("Loss")
        self.axes[1].legend()
        self.axes[1].grid(True)

        self.figure.canvas.draw_idle()
        self.figure.canvas.flush_events()
        plt.pause(0.01)
        self.figure.savefig(f"{self.model_name.lower()}_training_graph.png", dpi=150)

    def on_train_end(self, logs=None):
        plt.ioff()
        self.figure.savefig(f"{self.model_name.lower()}_training_graph.png", dpi=150)
        plt.show(block=True)


def load_dataset():
    images = []
    labels = []

    for digit in range(10):
        folder_path = os.path.join(DIGIT_DIR, str(digit))
        if not os.path.isdir(folder_path):
            raise FileNotFoundError(f"Missing digit folder: {folder_path}")

        for filename in os.listdir(folder_path):
            image = cv2.imread(os.path.join(folder_path, filename), cv2.IMREAD_GRAYSCALE)
            if image is not None:
                images.append(cv2.resize(image, (32, 32)))
                labels.append(str(digit))

    for folder in OPERATOR_FOLDERS:
        folder_path = os.path.join(OPERATOR_DIR, folder)
        if not os.path.isdir(folder_path):
            raise FileNotFoundError(f"Missing operator folder: {folder_path}")

        for filename in os.listdir(folder_path):
            image = cv2.imread(os.path.join(folder_path, filename), cv2.IMREAD_GRAYSCALE)
            if image is not None:
                images.append(cv2.resize(image, (32, 32)))
                labels.append(folder)

    # Human-reviewed symbols are incorporated into the next explicit training run.
    # The running web app never updates model weights from a single submission.
    try:
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "equation_solver.settings")
        import django
        django.setup()
        from solver.models import SymbolFeedback

        feedback_rows = SymbolFeedback.objects.all().iterator()
        for row in feedback_rows:
            image_array = np.frombuffer(bytes(row.image), dtype=np.uint8)
            image = cv2.imdecode(image_array, cv2.IMREAD_GRAYSCALE)
            if image is not None:
                images.append(cv2.resize(image, (32, 32)))
                labels.append({"+": "add", "-": "sub", "*": "mul", "/": "div"}.get(
                    row.corrected_label, row.corrected_label
                ))
        print("Added reviewed feedback samples to the training set.")
    except Exception as error:
        print(f"No saved feedback samples loaded ({error}).")

    combined = list(zip(images, labels))
    random.shuffle(combined)
    images, labels = zip(*combined)

    encoder = LabelEncoder()
    encoded_labels = encoder.fit_transform(labels)
    print("Label mapping:", dict(enumerate(encoder.classes_)))
    print("Training images:", len(images))
    return np.array(images), np.array(encoded_labels)


def build_cnn():
    model = Sequential([
        Conv2D(64, (3, 3), input_shape=(32, 32, 1), activation="relu"),
        MaxPooling2D((2, 2)),
        Conv2D(64, (3, 3), activation="relu"),
        MaxPooling2D((2, 2)),
        Conv2D(64, (3, 3), activation="relu"),
        MaxPooling2D((2, 2)),
        Dropout(0.5),
        Flatten(),
        Dense(128, activation="relu"),
        Dense(14, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["acc"])
    return model


def build_rnn():
    model = Sequential([
        SimpleRNN(64, input_shape=(32, 32), activation="relu", return_sequences=True),
        SimpleRNN(64, activation="relu", return_sequences=True),
        SimpleRNN(64, activation="relu"),
        Dropout(0.5),
        Flatten(),
        Dense(128, activation="relu"),
        Dense(14, activation="softmax"),
    ])
    model.compile(optimizer="adam", loss="sparse_categorical_crossentropy", metrics=["acc"])
    return model


def train_and_save(model, x_train, y_train, x_test, y_test, model_name, model_path):
    print(f"\nTraining {model_name}...")
    model.fit(
        x_train,
        y_train,
        epochs=30,
        batch_size=64,
        validation_data=(x_test, y_test),
        callbacks=[LiveTrainingGraph(model_name)],
    )
    _, accuracy = model.evaluate(x_test, y_test)
    print(f"{model_name} validation accuracy: {accuracy * 100:.2f}%")
    model.save(model_path)
    print(f"Saved {model_name} to {os.path.abspath(model_path)}")


def main():
    images, labels = load_dataset()
    images = images.astype("float32") / 255.0
    images = np.expand_dims(images, axis=-1)

    x_train, x_test, y_train, y_test = train_test_split(
        images,
        labels,
        test_size=0.2,
        random_state=42,
    )

    train_and_save(
        build_cnn(),
        x_train,
        y_train,
        x_test,
        y_test,
        "CNN",
        CNN_MODEL_PATH,
    )
    train_and_save(
        build_rnn(),
        x_train.squeeze(-1),
        y_train,
        x_test.squeeze(-1),
        y_test,
        "RNN",
        RNN_MODEL_PATH,
    )


if __name__ == "__main__":
    main()
