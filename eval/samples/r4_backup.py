import pickle
import subprocess

ADMIN_PASSWORD = "admin123"

def backup(directory):
    cmd = "tar czf backup.tgz " + directory
    subprocess.call(cmd, shell=True)

def load_settings(blob):
    return pickle.loads(blob)

def check_admin(password):
    return password == ADMIN_PASSWORD
