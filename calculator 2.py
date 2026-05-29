import sys
import time
import cv2
import numpy as np
import mediapipe as mp
from PyQt5.QtWidgets import QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit, \
    QLabel, QProgressBar
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QPoint
from PyQt5.QtGui import QImage, QPixmap, QFont
import pyautogui
import logging
from collections import deque

# تنظیمات لاگ
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# تنظیمات ماوس
pyautogui.FAILSAFE = False
pyautogui.PAUSE = 0
SCREEN_WIDTH, SCREEN_HEIGHT = pyautogui.size()
MOUSE_SMOOTHING_FACTOR = 0.3
CLICK_COOLDOWN = 0.5

class CalculatorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Code rah Calculator")
        self.setGeometry(100, 100, 1280, 720)

        # تنظیمات Mediapipe
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7)
        self.mp_drawing = mp.solutions.drawing_utils

        # متغیرها
        self.current_expression = ""
        self.mouse_position_history = deque(maxlen=5)
        self.last_click_time = 0

        # تنظیمات وب‌کم
        self.cap = None
        for index in range(3):
            self.cap = cv2.VideoCapture(index)
            if self.cap.isOpened():
                logging.info(f"Webcam opened successfully on index {index}")
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                break
            else:
                self.cap.release()
                self.cap = None

        if not self.cap:
            logging.error("Cannot open any webcam")
            self.webcam_label = QLabel("Cannot open webcam")
        else:
            self.webcam_label = QLabel()

        # تنظیمات تم نئونی
        self.setStyleSheet("""
            QMainWindow {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #1E1E2E, stop:1 #2E2E4E);
            }
            QLineEdit {
                background: #2A2A3A;
                color: #00FFDD;
                border: 2px solid #00B7EB;
                border-radius: 12px;
                padding: 12px;
                font-size: 20px;
                font-family: 'Roboto';
                box-shadow: 0 0 15px rgba(0, 183, 235, 0.5);
            }
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00B7EB, stop:1 #FF007A);
                color: white;
                border-radius: 15px;
                font-size: 18px;
                font-family: 'Roboto';
                padding: 12px;
                border: none;
                box-shadow: 0 0 10px rgba(0, 183, 235, 0.7);
                transition: all 0.3s ease;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00DDEB, stop:1 #FF3399);
                box-shadow: 0 0 20px rgba(0, 183, 235, 1);
                transform: scale(1.1);
            }
            QPushButton:pressed {
                background: #005F73;
                box-shadow: 0 0 5px rgba(0, 183, 235, 0.3);
                transform: scale(0.95);
            }
            QProgressBar {
                border: 2px solid #00B7EB;
                border-radius: 15px;
                background: #2A2A3A;
                color: #00FFDD;
                font-family: 'Roboto';
                font-size: 14px;
                box-shadow: 0 0 15px rgba(0, 183, 235, 0.5);
            }
            QProgressBar::chunk {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #00B7EB, stop:1 #FF007A);
                border-radius: 12px;
            }
            QLabel {
                color: #00FFDD;
                font-family: 'Roboto';
                font-size: 16px;
                text-shadow: 0 0 10px rgba(0, 183, 235, 0.7);
            }
        """)

        # ویجت اصلی
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QHBoxLayout(self.central_widget)

        # فریم ماشین حساب
        self.calculator_frame = QWidget()
        self.calculator_layout = QVBoxLayout(self.calculator_frame)

        # ویجت نمایش
        self.display_widget = QWidget()
        self.display_layout = QVBoxLayout(self.display_widget)
        self.display_layout.setContentsMargins(0, 0, 0, 0)

        # صفحه نمایش
        self.display = QLineEdit()
        self.display.setAlignment(Qt.AlignRight)
        self.display.setReadOnly(True)
        self.display.setFixedHeight(70)
        self.display.setFont(QFont("Roboto", 20))
        self.display_layout.addWidget(self.display)

        # Progress Bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(35)
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)

        self.progress_label = QLabel("در حال محاسبه...")
        self.progress_label.setAlignment(Qt.AlignCenter)
        self.progress_label.setVisible(False)

        self.display_layout.addWidget(self.progress_bar)
        self.display_layout.addWidget(self.progress_label)
        self.calculator_layout.addWidget(self.display_widget)

        # دکمه‌های ماشین حساب
        self.buttons = [
            ('(', '(', None), (')', ')', None), ('%', '%', None), ('/', '/', None),
            ('7', '7', None), ('8', '8', None), ('9', '9', None), ('*', '*', None),
            ('4', '4', None), ('5', '5', None), ('6', '6', None), ('-', '-', None),
            ('1', '1', None), ('2', '2', None), ('3', '3', None), ('+', '+', None),
            (' Sew', '0', None), ('.', '.', None), ('=', '=', self.calculate), ('C', 'C', self.clear)
        ]

        # شبکه دکمه‌ها
        self.button_layout = QVBoxLayout()
        for i in range(0, len(self.buttons), 4):
            row_layout = QHBoxLayout()
            for text, value, func in self.buttons[i:i + 4]:
                btn = QPushButton(text)
                btn.setFixedSize(100, 100)
                if func:
                    btn.clicked.connect(func)
                else:
                    btn.clicked.connect(lambda checked, v=value: self.add_to_expression(v))
                row_layout.addWidget(btn)
            self.button_layout.addLayout(row_layout)
        self.calculator_layout.addLayout(self.button_layout)
        self.main_layout.addWidget(self.calculator_frame)

        # فریم وب‌کم
        self.webcam_frame = QWidget()
        self.webcam_frame.setStyleSheet("""
            QWidget {
                background: #2A2A3A;
                border-radius: 15px;
                box-shadow: 0 0 20px rgba(0, 183, 235, 0.7);
            }
        """)
        self.webcam_layout = QVBoxLayout(self.webcam_frame)
        self.webcam_label.setFixedSize(640, 480)
        self.webcam_layout.addWidget(self.webcam_label)
        self.main_layout.addWidget(self.webcam_frame)

        # تایمر وب‌کم
        self.timer = QTimer()
        self.timer.timeout.connect(self.update_webcam)
        self.timer.start(30)

        # انیمیشن Progress Bar
        self.progress_animation = QPropertyAnimation(self.progress_bar, b"value")
        self.progress_animation.setDuration(5000)  # 5 ثانیه برای سرعت بیشتر
        self.progress_animation.setStartValue(0)
        self.progress_animation.setEndValue(100)
        self.progress_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.progress_animation.finished.connect(self.show_result)

    def add_to_expression(self, value):
        if not self.progress_bar.isVisible():
            self.current_expression += value
            self.display.setText(self.current_expression)

    def clear(self):
        self.current_expression = ""
        self.display.setText(self.current_expression)
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        self.display.setVisible(True)
        self.progress_animation.stop()

        # انیمیشن ظاهر شدن نمایشگر
        self.display_animation = QPropertyAnimation(self.display, b"windowOpacity")
        self.display_animation.setDuration(500)
        self.display_animation.setStartValue(0.0)
        self.display_animation.setEndValue(1.0)
        self.display_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.display_animation.start()

    def calculate(self):
        if not self.current_expression:
            return

        # انیمیشن محو شدن نمایشگر
        self.display_animation = QPropertyAnimation(self.display, b"pos")
        self.display_animation.setDuration(500)
        self.display_animation.setStartValue(self.display.pos())
        self.display_animation.setEndValue(QPoint(self.display.pos().x(), self.display.pos().y() - 20))
        self.display_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.display_animation.finished.connect(self.show_progress)
        self.display_animation.start()

    def show_progress(self):
        self.display.setVisible(False)
        self.progress_bar.setVisible(True)
        self.progress_label.setVisible(True)

        # انیمیشن ظاهر شدن Progress Bar
        self.progress_bar_animation = QPropertyAnimation(self.progress_bar, b"windowOpacity")
        self.progress_bar_animation.setDuration(500)
        self.progress_bar_animation.setStartValue(0.0)
        self.progress_bar_animation.setEndValue(1.0)
        self.progress_bar_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.progress_bar_animation.start()

        self.progress_animation.start()

    def show_result(self):
        self.progress_bar.setVisible(False)
        self.progress_label.setVisible(False)
        self.display.setVisible(True)
        self.display.setText("Hello World!")
        self.current_expression = ""

        # انیمیشن ظاهر شدن نمایشگر با افکت اسلاید
        self.display_animation = QPropertyAnimation(self.display, b"pos")
        self.display_animation.setDuration(500)
        self.display_animation.setStartValue(QPoint(self.display.pos().x(), self.display.pos().y() + 20))
        self.display_animation.setEndValue(self.display.pos())
        self.display_animation.setEasingCurve(QEasingCurve.InOutCubic)
        self.display_animation.start()

        logging.info("Calculation completed with Hello World!")

    def update_webcam(self):
        if not self.cap or not self.cap.isOpened():
            logging.warning("Webcam not available")
            return

        ret, frame = self.cap.read()
        if not ret:
            logging.error("Failed to capture frame from webcam")
            return

        frame = cv2.flip(frame, 1)
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.hands.process(frame_rgb)

        if results.multi_hand_landmarks:
            for hand_landmarks, hand_info in zip(results.multi_hand_landmarks, results.multi_handedness):
                self.mp_drawing.draw_landmarks(frame_rgb, hand_landmarks, self.mp_hands.HAND_CONNECTIONS,
                    landmark_drawing_spec=self.mp_drawing.DrawingSpec(color=(0, 255, 255), thickness=2, circle_radius=4),
                    connection_drawing_spec=self.mp_drawing.DrawingSpec(color=(255, 0, 255), thickness=2))

                fingers = [False] * 5
                landmarks = hand_landmarks.landmark
                direction = hand_info.classification[0].label

                if direction == "Right":
                    fingers[0] = landmarks[4].x < landmarks[3].x
                else:
                    fingers[0] = landmarks[4].x > landmarks[3].x

                for i in range(1, 5):
                    fingers[i] = landmarks[(4 * i) + 4].y < landmarks[(4 * i) + 2].y

                if fingers[1] and not fingers[2] and not fingers[3] and not fingers[4]:
                    try:
                        index_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.INDEX_FINGER_TIP]
                        mouse_x = index_tip.x * SCREEN_WIDTH
                        mouse_y = index_tip.y * SCREEN_HEIGHT

                        if self.mouse_position_history:
                            prev_x, prev_y = self.mouse_position_history[-1]
                            mouse_x = prev_x + MOUSE_SMOOTHING_FACTOR * (mouse_x - prev_x)
                            mouse_y = prev_y + MOUSE_SMOOTHING_FACTOR * (mouse_y - prev_y)

                        self.mouse_position_history.append((mouse_x, mouse_y))
                        mouse_x = max(0, min(mouse_x, SCREEN_WIDTH - 1))
                        mouse_y = max(0, min(mouse_y, SCREEN_HEIGHT - 1))
                        pyautogui.moveTo(mouse_x, mouse_y)

                        h, w, _ = frame_rgb.shape
                        index_x = int(index_tip.x * w)
                        index_y = int(index_tip.y * h)
                        cv2.circle(frame_rgb, (index_x, index_y), 15, (0, 255, 255), -1)
                        cv2.circle(frame_rgb, (index_x, index_y), 20, (0, 255, 255, 100), 2)  # افکت نئونی

                        if fingers[0]:
                            current_time = time.time()
                            if current_time - self.last_click_time > CLICK_COOLDOWN:
                                pyautogui.click()
                                self.last_click_time = current_time
                                thumb_tip = hand_landmarks.landmark[self.mp_hands.HandLandmark.THUMB_TIP]
                                thumb_x = int(thumb_tip.x * w)
                                thumb_y = int(thumb_tip.y * h)
                                cv2.circle(frame_rgb, (thumb_x, thumb_y), 15, (255, 0, 255), -1)
                                cv2.circle(frame_rgb, (thumb_x, thumb_y), 20, (255, 0, 255, 100), 2)
                                logging.info("Mouse clicked")
                    except Exception as e:
                        logging.error(f"Mouse control error: {e}")

        h, w, ch = frame_rgb.shape
        bytes_per_line = ch * w
        try:
            qt_image = QImage(frame_rgb.data, w, h, bytes_per_line, QImage.Format_RGB888)
            self.webcam_label.setPixmap(QPixmap.fromImage(qt_image))
        except Exception as e:
            logging.error(f"Error displaying webcam image: {e}")

    def closeEvent(self, event):
        if self.cap:
            self.cap.release()
        self.progress_animation.stop()
        event.accept()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # برای سازگاری بهتر با تم‌های سفارشی
    window = CalculatorWindow()
    window.show()
    sys.exit(app.exec_())