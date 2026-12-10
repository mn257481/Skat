import cv2
import numpy as np

# TODO Use Euler number (should be 1 because 1 object - 0 holes);
# TODO Find the color average and see if it roughly matches green (what if lighting is imperfect?)
# TODO What if cards are disjoint? (Four possible cases: aligned joined, joined at an angle, aligned disjoint and disjoint at an angle)
def calculate_scat_score(frame, contour):
    fcY = frame.shape[0] // 2
    fcX = frame.shape[1] // 2

    # Needs to be bigger than a couple pixels
    area = cv2.contourArea(contour)
    if area < 128:
        return 0

    # Distance of the contour's center to the center of the frame
    M = cv2.moments(contour)
    if M["m00"] != 0:
        ccX = int(M["m10"] / M["m00"])
        ccY = int(M["m01"] / M["m00"])
    else:
        ccX = 0
        ccY = 0

    distance = np.hypot(abs(fcX - ccX), abs(fcY - ccY))

    # The shape of the contour
    epsilon = 0.01 * cv2.arcLength(contour, True)
    approx = cv2.approxPolyDP(contour, epsilon, True)

    # How many more/less sides does it have than a rectangle
    approx_sides = len(approx)
    expected_sides_diff = abs(4 - approx_sides)

    return (1/distance) * (1/(expected_sides_diff + 1))

def find_scat_position(frame):
    imgray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    blurred = cv2.blur(frame, (3, 3))

    # Only include white parts
    only_white_gray = cv2.inRange(blurred, np.array([100, 100, 100]), np.array([255, 255, 255]))
    only_white = cv2.cvtColor(only_white_gray, cv2.COLOR_GRAY2BGR)

    contours, hierarchy = cv2.findContours(only_white_gray, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    for idx in range(len(contours)):
        cv2.drawContours(only_white, contours, idx, tuple(np.random.random(size=3) * 256), -1)
    # cv2.imshow("closing", only_white)
    # print(f"Amount of countours: {len(contours)}")

    # Find the most rectangular and closest to the center
    best_scat_contour = contours[0]
    best_scat_score = calculate_scat_score(frame, best_scat_contour)
    for idx in range(1, len(contours)):
        contour = contours[idx]
        score = calculate_scat_score(frame, contour)
        if score > best_scat_score:
            best_scat_contour = contour
            best_scat_score = score
            # print(best_scat_score)

    epsilon = 0.01 * cv2.arcLength(best_scat_contour, True)
    approx = cv2.approxPolyDP(best_scat_contour, epsilon, True)
    # cv2.drawContours(img, [approx], -1, tuple(np.random.random(size=3) * 256), -1)
    # cv2.imshow("WAH", img)

    M = cv2.moments(best_scat_contour)
    cX = int(M["m10"] / M["m00"])
    cY = int(M["m01"] / M["m00"])
    return cX, cY

def mark_scat_position(ovarlays_frame, scat_position):
    cv2.circle(ovarlays_frame, center=(scat_position[0], scat_position[1]), radius=8, color=(0, 127, 0), thickness=-1)

    text_size = cv2.getTextSize("Scat", cv2.FONT_HERSHEY_SIMPLEX, 1, 2)[0]
    textX = text_size[0] // 2
    cv2.putText(ovarlays_frame, "Scat", (scat_position[0] - textX, scat_position[1] + 42), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)