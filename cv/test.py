import cv2
import numpy as np

def find_scat_position(frame):
    video_size = frame.shape

    imgray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    thresh = cv2.adaptiveThreshold(imgray, 255, cv2.ADAPTIVE_THRESH_MEAN_C,
                                               cv2.THRESH_BINARY_INV, 11, 2)

    # Remove borders (border is 1/24th of the image size)
    crop_resolution_div = 24
    thresh[0:video_size[0] // crop_resolution_div, :] = 0
    thresh[-video_size[0] // crop_resolution_div:video_size[0], :] = 0
    thresh[:, 0:video_size[1] // crop_resolution_div] = 0
    thresh[:, -video_size[1] // crop_resolution_div:video_size[1]] = 0

    # Noise reduction
    kernel = np.ones((3, 3), np.uint8)
    eroded = cv2.erode(thresh, kernel, iterations=1)
    # Scat pile pronunciation
    kernel = np.ones((32, 32), np.uint8)
    dilated = cv2.dilate(eroded, kernel, iterations=1)

    contours, hierarchy = cv2.findContours(dilated, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    print(f"Amount of countours: {len(contours)}")
    M = cv2.moments(contours[0])
    cX = int(M["m10"] / M["m00"])
    cY = int(M["m01"] / M["m00"])

    return cX, cY

def mark_scat_position(frame, scat_position):
    cv2.circle(frame, center=(scat_position[0], scat_position[1]), radius=8, color=(0, 127, 0), thickness=-1)

    text_size = cv2.getTextSize("Scat", cv2.FONT_HERSHEY_SIMPLEX, 1, 2)[0]
    textX = text_size[0] // 2
    cv2.putText(frame, "Scat", (scat_position[0] - textX, scat_position[1] + 42), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 0), 2)

if __name__ == "__main__":
    file_name = '../demos/1.mp4'

    # Creating a VideoCapture object to read the video
    cap = cv2.VideoCapture(file_name)

    if not cap.isOpened():
        print(f"Failed to open the video \"{file_name}\"!")
        exit(1)

    # Find Scat's position from the first frame
    ret, frame = cap.read()
    scat_position = find_scat_position(frame)

    # Loop until the end of the video
    while cap.isOpened():

        # Capture frame-by-frame
        ret, frame = cap.read()

        mark_scat_position(frame, scat_position)

        cv2.imshow('Game', frame)
        # define q as the exit button
        if cv2.waitKey(25) & 0xFF == ord('q'):
            break

    # release the video capture object
    cap.release()
    # Closes all the windows currently opened.
    cv2.destroyAllWindows()