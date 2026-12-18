#!/usr/bin/env python
"""Remote-exec helper for the PetFinder GPU box.

Usage:
  python ssh.py "command"            # run one command, stream stdout
  python ssh.py --put local remote   # upload a file/dir
  python ssh.py --get remote local   # download a file/dir
  python ssh.py --bg "cmd"           # run detached, log to ~/remote_logs/<ts>.log
"""
import os
import re
import sys
import posixpath
import paramiko

HOST, PORT, USER, PWD = "192.168.210.199", 49156, "mony", "Czl1985"
ROOT = os.path.dirname(os.path.abspath(__file__))

# Git Bash (MSYS) rewrites args like /home/x into C:/.../Git/home/x. Undo that.
_MSYS_FIX = re.compile(r"^[A-Za-z]:[/\\].*?[/\\](?=(home|root|tmp|opt|mnt|var|usr|srv|etc|root)/)")


def posix_arg(p):
    """Normalise a remote path argument back to a POSIX path."""
    if not p:
        return p
    p = p.replace("\\", "/")
    m = _MSYS_FIX.match(p)
    if m:
        p = p[m.end() - 1:]
    return p


def client():
    c = paramiko.SSHClient()
    c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    c.connect(HOST, port=PORT, username=USER, password=PWD, timeout=30)
    return c


def run(cmd, timeout=None):
    c = client()
    try:
        _, o, e = c.exec_command(cmd, timeout=timeout)
        out = o.read().decode(errors="replace")
        err = e.read().decode(errors="replace")
        return out, err
    finally:
        c.close()


def main():
    args = sys.argv[1:]
    if args and args[0] == "--put":
        local, remote = os.path.abspath(args[1]), posix_arg(args[2])
        c = client()
        sftp = c.open_sftp()
        try:
            if os.path.isdir(local):
                base = posixpath.dirname(remote.rstrip("/")) or "."
                os.makedirs(base, exist_ok=True) if False else None
                sftp.mkdir(base) if not _exists(sftp, base) else None
                for name in os.listdir(local):
                    lp = os.path.join(local, name)
                    if os.path.isfile(lp):
                        rp = posixpath.join(remote, name)
                        _mkdirs(sftp, posixpath.dirname(rp))
                        sftp.put(lp, rp)
                        print("uploaded", rp)
            else:
                _mkdirs(sftp, posixpath.dirname(remote))
                sftp.put(local, remote)
                print("uploaded", remote)
        finally:
            sftp.close()
            c.close()
        return

    if args and args[0] == "--get":
        remote, local = posix_arg(args[1]), os.path.abspath(args[2])
        c = client()
        sftp = c.open_sftp()
        try:
            if _isdir(sftp, remote):
                os.makedirs(local, exist_ok=True)
                for name in sftp.listdir(remote):
                    rp = posixpath.join(remote, name)
                    if _isdir(sftp, rp):
                        sftp.get(rp, os.path.join(local, name), recursive=True)
                    else:
                        sftp.get(rp, os.path.join(local, name))
                    print("downloaded", name)
            else:
                os.makedirs(os.path.dirname(local) or ".", exist_ok=True)
                sftp.get(remote, local)
                print("downloaded", remote)
        finally:
            sftp.close()
            c.close()
        return

    if args and args[0] == "--bg":
        cmd = args[1]
        c = client()
        sftp = c.open_sftp()
        _mkdirs(sftp, "/home/mony/remote_logs")
        stamp = str(abs(hash(cmd)) % 100000)
        log = f"/home/mony/remote_logs/job_{stamp}.log"
        full = f"nohup bash -lc {cmd!r} > {log} 2>&1 < /dev/null & echo started {log}"
        _, o, _ = c.exec_command(full)
        print(o.read().decode(errors="replace").strip())
        sftp.close()
        c.close()
        return

    cmd = " ".join(args)
    out, err = run(cmd, timeout=1800)
    sys.stdout.write(out)
    if err.strip():
        sys.stderr.write("\n[stderr]\n" + err)
    sys.stdout.write(err)


def _exists(sftp, p):
    try:
        sftp.stat(p)
        return True
    except IOError:
        return False


def _isdir(sftp, p):
    try:
        return sftp.stat(p).st_mode & 0o40000 != 0
    except IOError:
        return False


def _mkdirs(sftp, p):
    if not p or p == "/":
        return
    if _exists(sftp, p):
        return
    _mkdirs(sftp, posixpath.dirname(p))
    try:
        sftp.mkdir(p)
    except IOError:
        pass


if __name__ == "__main__":
    main()
