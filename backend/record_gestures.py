# Records the gesture templates that dollarpy uses to recognize gestures.
#   python record_gestures.py              records only the gestures that are missing
#   python record_gestures.py --all        records all five again
#   python record_gestures.py login logout records just these gestures again
# Close run.py first, because the webcam can only be used by one program.

import sys

import cv2

import config
import gestures


def main():
    templates = gestures.load_templates()
    arguments = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--all" in sys.argv:
        wanted = list(config.GESTURE_NAMES)
    elif arguments:
        wanted = [a for a in arguments if a in config.GESTURE_NAMES]
    else:
        wanted = [name for name in config.GESTURE_NAMES if name not in templates]
    if not wanted:
        print("All gestures are already recorded. Use --all to record them again.")
        return
    print("Gestures to record:", ", ".join(wanted))

    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        print("Cannot open camera number", config.CAMERA_INDEX, "- run check_cameras.py first.")
        return
    hands = gestures.create_hands()
    segmenter = gestures.Segmenter()
    finished_all = True

    for name in wanted:
        samples = []
        flash_message = ""
        flash_count = 0
        while len(samples) < config.SAMPLES_PER_GESTURE:
            ok, frame = cap.read()
            if not ok:
                finished_all = False
                break
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            point = gestures.find_hand_point(frame, rgb, hands)
            points = segmenter.update(point)
            if points is not None:
                samples.append([[x, y] for x, y in points])
                flash_message = "Saved sample " + str(len(samples))
                flash_count = 40
                print(name, "- saved sample", len(samples), "of", config.SAMPLES_PER_GESTURE)

            gestures.draw_text(frame, "Gesture: " + name.upper() + "  (sample "
                               + str(len(samples) + 1) + " of " + str(config.SAMPLES_PER_GESTURE) + ")", 30, (0, 255, 255))
            gestures.draw_text(frame, config.GESTURE_HELP[name], 60)
            if segmenter.recording:
                gestures.draw_trail(frame, segmenter.points)
                gestures.draw_text(frame, "Recording movement...", 90, (0, 255, 255))
            elif segmenter.in_cooldown():
                gestures.draw_text(frame, "Wait a moment...", 90)
            elif flash_count > 0:
                gestures.draw_text(frame, flash_message, 90, (0, 255, 0))
            else:
                gestures.draw_text(frame, "Make the gesture, then hold your hand still", 90)
            if flash_count > 0:
                flash_count -= 1
            gestures.draw_text(frame, "Press q to quit", frame.shape[0] - 15)

            cv2.imshow("AlphaBuild - record gestures", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                finished_all = False
                break
        if not finished_all:
            break
        templates[name] = samples

    cap.release()
    cv2.destroyAllWindows()
    hands.close()

    if finished_all:
        gestures.save_templates(templates)
        print("Done. Templates saved to", config.TEMPLATES_FILE)
    else:
        print("Recording was stopped. Nothing was saved.")


main()
