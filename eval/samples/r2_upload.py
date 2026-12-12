import os

UPLOAD_DIR = "/srv/uploads"

def read_upload(filename):
    path = os.path.join(UPLOAD_DIR, filename)
    f = open(path)
    data = f.read()
    return data

def save_lines(lines, target):
    try:
        out = open(target, "w")
        for l in lines: out.write(l)
    except:
        pass
