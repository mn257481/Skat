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
    print(f"Amount of countours: {len(contours)}")

    cv2.imshow("dilute", only_white_gray)

# # TODO Instead get an approximate color from the scanned ones and see if the colors inside roughly match them
# # TODO If it works better, it should allow to discern different card types as well
# # TODO But it may require correctly identifying the entire card unless we again ignore unsaturated/light/dark pixels?
#
# SAT_MIN = 30
# VAL_MIN = 30
# HUE_BINS = 8 # how many bins to split hue into
# BIN_MIN_FRACTION = 0.005 # a bin only counts if it holds BIN_MIN_FRACTION of the colorful pixels
# # MIN_COLORFUL_RATIO = 0.01 # at least MIN_COLORFUL_RATIO of the contour's pixels must be colorful
# CARD_SCORE_THRESHOLD = 0.3
#
# def color_score(hsv_image, contour):
#     """Return a 0..1 score for how many different colors are inside the contour."""
#     x, y, w, h = cv2.boundingRect(contour)
#     bbox_hsv = hsv_image[y:y+h, x:x+w]
#
#     # Filled mask of the contour, in ROI coordinates
#     mask = np.zeros((h, w), dtype=np.uint8)
#     cv2.drawContours(mask, [contour - [x, y]], 0, 255, -1)
#
#     pixels = bbox_hsv[mask > 0]
#     if len(pixels) == 0:
#         return 0.0
#
#     # Keep only pixels that actually have color (not white/gray/black)
#     colorful = pixels[(pixels[:, 1] > SAT_MIN) & (pixels[:, 2] > VAL_MIN)]
#     # if (len(colorful) / len(pixels)) < MIN_COLORFUL_RATIO:
#     #     return 0.0
#
#     hist, _ = np.histogram(colorful[:, 0], bins=HUE_BINS, range=(0, 180))
#     occupied = np.count_nonzero(hist > BIN_MIN_FRACTION * len(colorful))
#
#     return occupied / HUE_BINS
#
# # It can track either if the cards are facing away from the camera or towards the camera
# def test_card_detection(frame, ovarlays_frame):
#     imgray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
#
#     kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(4,4))
#     gradient_closing = cv2.morphologyEx(imgray, cv2.MORPH_GRADIENT, kernel)
#
#     ret, thresh = cv2.threshold(gradient_closing, 30, 255, cv2.THRESH_BINARY)
#
#     kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (4,4))
#     dilute = cv2.morphologyEx(thresh, cv2.MORPH_DILATE, kernel)
#
#     contours, hierarchy = cv2.findContours(dilute, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
#     print(f"Amount of countours: {len(contours)}")
#
#     hsv_image = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
#     for contour in contours:
#         perimeter = cv2.arcLength(contour, True)
#         approx = cv2.approxPolyDP(contour, 0.03*perimeter, True)
#         cv2.drawContours(ovarlays_frame, [approx], 0, (255, 255, 255), 1)
#
#         # Does it contain a lot of colors?
#         score = color_score(hsv_image, contour)
#
#         if score >= CARD_SCORE_THRESHOLD:
#             M = cv2.moments(contour)
#             if M["m00"] == 0:
#                 continue
#             cx = int(M["m10"] / M["m00"])
#             cy = int(M["m01"] / M["m00"])
#
#             cv2.drawContours(ovarlays_frame, [approx], 0, (127, 0, 0), 2)
#             cv2.circle(ovarlays_frame, (cx, cy), radius=8, color=(127, 0, 0),
#                        thickness=-1)
#             cv2.putText(ovarlays_frame, f"Card ({score:.2f})", (cx + 12, cy - 12),
#                         cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2)
#
#     cv2.imshow("Close 8x8 Ellipse", ovarlays_frame)