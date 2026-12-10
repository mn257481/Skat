import cv2
import numpy as np

def test_card_detection(frame, ovarlays_frame):
    imgray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    blurred = cv2.blur(frame, (3, 3))

    # Only include white parts
    only_white_gray = cv2.inRange(blurred, np.array([100, 100, 100]), np.array([255, 255, 255]))
    only_white = cv2.cvtColor(only_white_gray, cv2.COLOR_GRAY2BGR)

    # kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(4,4))
    # gradient_closing = cv2.morphologyEx(imgray, cv2.MORPH_GRADIENT, kernel)
    #
    # ret, thresh = cv2.threshold(gradient_closing, 30, 255, cv2.THRESH_BINARY)
    #
    # kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4,4))
    # dilute = cv2.morphologyEx(thresh, cv2.MORPH_DILATE, kernel)

    contours, hierarchy = cv2.findContours(only_white_gray, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    # print(f"Amount of countours: {len(contours)}")
    for idx in range(len(contours)):
        cv2.drawContours(only_white, contours, idx, tuple(np.random.random(size=3) * 256), -1)
    cv2.imshow("WAH", only_white)

