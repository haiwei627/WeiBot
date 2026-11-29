import time
from pathlib import Path
import cv2
import mediapipe as mp
import serial
import argparse
import subprocess
import queue
import random
from reactions import FaceReactions
from webwork_listener import start_server, EVENTS, publish_face

p = argparse.ArgumentParser()
p.add_argument('--port', help='Optional Arduino serial port')
p.add_argument('--camera', type=int, default=1)
p.add_argument('--threshold', type=float, default=0.45)
p.add_argument('--seconds', type=float, default=2.0)
p.add_argument('--mute', action='store_true')
p.add_argument('--tts', action='store_true', help='Opt in to macOS system voice if no recording exists')
a = p.parse_args()
model = Path(__file__).with_name('face_landmarker.task')
if not model.exists():
    raise SystemExit('Run the setup script first to download the model.')
options = mp.tasks.vision.FaceLandmarkerOptions(
    base_options=mp.tasks.BaseOptions(model_asset_path=str(model)),
    running_mode=mp.tasks.vision.RunningMode.VIDEO,
    output_face_blendshapes=True, num_faces=1)
board = serial.Serial(a.port, 9600, timeout=0.1) if a.port else None
if board: time.sleep(2)
cam = cv2.VideoCapture(a.camera)
if not cam.isOpened():
    if board: board.close()
    raise SystemExit('Camera unavailable. Check permissions or try --camera 1.')
server = start_server()
print('WeiBot v1.6 listening on 127.0.0.1:8765', flush=True)
stats = {'correct':0, 'incorrect':0, 'unanswered':0}
last_result = 'Waiting for submission'
result_until = 0
voice = None
previous_box = None
face_reactions = FaceReactions(a.seconds, a.threshold)
face_message = ''
face_until = 0
VOICE_DIR = Path(__file__).parent / 'voices'
DIALOGUE = {'correct': "You're so cute when you get it right~", 'incorrect': "Silly goose! That's not how you do it!", 'unanswered': 'You still have an answer to finish.', 'drowsy': 'HEY!!! WAKE UP BOY!!', 'yawn': 'Tired already? GET BACK TO WORK', 'away': "Where'd you go I miss you...", 'return': "You're back!! I missed you~"}

def speak(event):
    global voice
    if a.mute: return
    prefix = {'incorrect':'wrong'}.get(event,event)
    clips = [f for f in VOICE_DIR.glob(prefix+'_*') if f.suffix.lower() in ('.mp3','.wav','.m4a','.aiff')] if VOICE_DIR.exists() else []
    if not clips and not a.tts: return
    if voice and voice.poll() is None: voice.terminate()
    try: voice = subprocess.Popen(['afplay',str(random.choice(clips))] if clips else ['say',DIALOGUE[event]])
    except OSError: pass

def draw_box(frame, landmarks, status, color):
    global previous_box
    h,w = frame.shape[:2]
    xs = [pt.x*w for pt in landmarks]; ys = [pt.y*h for pt in landmarks]
    new = ((min(xs)+max(xs))/2, (min(ys)+max(ys))/2, max(max(xs)-min(xs),max(ys)-min(ys))*1.25)
    previous_box = new if previous_box is None else tuple(.65*a+.35*b for a,b in zip(previous_box,new))
    cx,cy,size = previous_box
    x1=max(0,int(cx-size/2)); x2=min(w-1,int(cx+size/2))
    y1=max(0,int(cy-size/2)); y2=min(h-1,int(cy+size/2))
    if x2<=x1 or y2<=y1: return
    L=max(1,int(min(x2-x1,y2-y1)*.2))
    for x,y,dx,dy in [(x1,y1,1,1),(x2,y1,-1,1),(x1,y2,1,-1),(x2,y2,-1,-1)]:
        cv2.line(frame,(x,y),(x+dx*L,y),color,3); cv2.line(frame,(x,y),(x,y+dy*L),color,3)
    font=cv2.FONT_HERSHEY_SIMPLEX
    (tw,th),base=cv2.getTextSize(status,font,.65,2)
    tx=max(2,min(int(cx-tw/2),w-tw-4)); ty=max(th+5,y1-10)
    cv2.rectangle(frame,(tx-2,ty-th-3),(tx+tw+2,ty+base),(15,15,15),-1)
    cv2.putText(frame,status,(tx,ty),font,.65,color,2,cv2.LINE_AA)

closed_since = None
alerted = False
count = 0
last_stamp = -1
start = time.monotonic()
try:
    with mp.tasks.vision.FaceLandmarker.create_from_options(options) as detector:
        while True:
            ok, frame = cam.read()
            if not ok: break
            frame = cv2.flip(frame, 1)
            now = time.monotonic()
            while True:
                try: event = EVENTS.get_nowait()
                except queue.Empty: break
                stats[event] += 1
                last_result = {'correct':'CORRECT!','incorrect':'INCORRECT - try again','unanswered':'UNANSWERED'}[event]
                result_until = now + 5
                print('WeBWorK:', event, flush=True)
                speak(event)
                if board: board.write({'correct':b'C\n','incorrect':b'W\n','unanswered':b'U\n'}[event])
            stamp = max(last_stamp + 1, int((now-start)*1000))
            last_stamp = stamp
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), stamp)
            status = 'NO FACE'; color = (0, 190, 255); blink = jaw = smile = 0.0; duration = 0.0
            if result.face_blendshapes and result.face_landmarks:
                scores = {x.category_name: x.score for x in result.face_blendshapes[0]}
                blink = min(scores.get('eyeBlinkLeft',0), scores.get('eyeBlinkRight',0))
                jaw = scores.get('jawOpen',0)
                smile = (scores.get('mouthSmileLeft',0)+scores.get('mouthSmileRight',0))/2
                if blink >= a.threshold:
                    if closed_since is None: closed_since = now
                    duration = now - closed_since
                else:
                    closed_since = None; alerted = False
                if duration > a.seconds:
                    status = 'WAKE UP!'; color = (40,40,255)
                elif closed_since is not None: status = 'EYES CLOSED'
                elif jaw > 0.55: status = 'POSSIBLE YAWN'
                elif smile > 0.45: status = 'SMILING'; color = (80,220,80)
                else: status = 'AWAKE'; color = (80,220,80)
                h,w = frame.shape[:2]
                for i in (33,133,159,145,362,263,386,374,61,291,13,14):
                    pt = result.face_landmarks[0][i]
                    cv2.circle(frame,(int(pt.x*w),int(pt.y*h)),2,(255,220,30),-1)
                draw_box(frame,result.face_landmarks[0],status,color)
            else:
                closed_since = None; alerted = False; previous_box = None
            for event in face_reactions.update(now, bool(result.face_blendshapes and result.face_landmarks), blink, jaw):
                publish_face(event)
                face_message = {'drowsy':'WAKE UP / TAKE A BREAK','yawn':'POSSIBLE YAWN','away':'USER AWAY','return':'WELCOME BACK'}[event]
                face_until = now + 5
                print('Face:', event, flush=True)
                speak(event)
                if event == 'drowsy':
                    count += 1
                    if board: board.write(b'A\n')
            h,w = frame.shape[:2]
            cv2.rectangle(frame,(0,max(0,h-82)),(w,h),(25,25,25),-1)
            cv2.putText(frame,f'Eyes: {blink:.2f}  Jaw: {jaw:.2f}  Alerts: {count}',(10,h-59),cv2.FONT_HERSHEY_SIMPLEX,.48,(230,230,230),1)
            cv2.putText(frame,f'WeBWorK: correct {stats["correct"]} / wrong {stats["incorrect"]} / blank {stats["unanswered"]}',(10,h-35),cv2.FONT_HERSHEY_SIMPLEX,.48,(230,230,230),1)
            cv2.putText(frame,last_result if now<result_until else face_message if now<face_until else 'Monitoring WeBWorK | Q to quit',(10,h-12),cv2.FONT_HERSHEY_SIMPLEX,.5,(80,220,80) if last_result=='CORRECT!' else (0,210,255),1)
            cv2.imshow('Camera',frame)
            if cv2.waitKey(1)&0xff == ord('q'): break
finally:
    server.shutdown(); server.server_close()
    cam.release(); cv2.destroyAllWindows()
    if board: board.close()

    if voice and voice.poll() is None: voice.terminate()
