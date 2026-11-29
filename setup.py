from pathlib import Path
import urllib.request
import subprocess
import sys
root = Path(__file__).resolve().parent
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', str(root/'requirements.txt')])
model = root/'face_landmarker.task'
if not model.exists():
    print('Downloading pretrained face model...')
    tmp = model.with_suffix('.tmp')
    urllib.request.urlretrieve('https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task', tmp)
    tmp.replace(model)
print('Setup complete.')
