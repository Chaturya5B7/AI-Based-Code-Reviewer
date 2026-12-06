"""
Multi-language code execution engine.
Runs code in a subprocess with a timeout and returns stdout/stderr.
"""

import subprocess
import tempfile
import os
import shutil

# Maps language → (file extension, run command builder)
# Command builder receives the temp file path and returns a list of args.

def _cmd_python(path):
    return ["python", path]

def _cmd_javascript(path):
    return ["node", path]

def _cmd_java(path):
    return None  # special case

def _cmd_c(path):
    return None  # special case

def _cmd_cpp(path):
    return None  # special case


LANGUAGE_CONFIG = {
    "Python":     (".py",   _cmd_python),
    "JavaScript": (".js",   _cmd_javascript),
    "Java":       (".java", _cmd_java),   # special
    "C":          (".c",    _cmd_c),      # special
    "C++":        (".cpp",  _cmd_cpp),    # special
    "HTML":       (".html", None),        # browser preview
    "CSS":        (".css",  None),        # browser preview
}

TIMEOUT = 10  # seconds


def _run(cmd, timeout=TIMEOUT, cwd=None):
    """Run a command, return (stdout, stderr, timed_out)."""
    try:
        result = subprocess.run(
            cmd,
            capture_output=True, text=True,
            timeout=timeout, cwd=cwd
        )
        return result.stdout.strip(), result.stderr.strip(), False
    except subprocess.TimeoutExpired:
        return "", "", True
    except FileNotFoundError as e:
        return "", f"Runtime not found: {e.filename}. Please install it.", False


def _check_runtime(binary: str) -> bool:
    return shutil.which(binary) is not None


def execute(code: str, language: str) -> dict:
    """
    Execute code and return:
      {
        "stdout": str,
        "stderr": str,
        "timed_out": bool,
        "runtime_missing": bool,
        "missing_name": str,
        "not_supported": bool,
      }
    """
    base = {
        "stdout": "", "stderr": "",
        "timed_out": False,
        "runtime_missing": False, "missing_name": "",
        "not_supported": False,
    }

    if language not in LANGUAGE_CONFIG:
        base["not_supported"] = True
        return base

    ext, cmd_fn = LANGUAGE_CONFIG[language]

    # ── Java ─────────────────────────────────────────────────────────────────
    if language == "Java":
        if not _check_runtime("javac"):
            base["runtime_missing"] = True
            base["missing_name"] = "Java JDK (javac)"
            return base

        # Extract public class name or default to Main
        import re
        match = re.search(r"public\s+class\s+(\w+)", code)
        class_name = match.group(1) if match else "Main"
        if not match:
            code = f"public class Main {{\n{code}\n}}"
            class_name = "Main"

        tmpdir = tempfile.mkdtemp()
        try:
            src = os.path.join(tmpdir, f"{class_name}.java")
            with open(src, "w", encoding="utf-8") as f:
                f.write(code)
            # Compile
            cout, cerr, timed = _run(["javac", src], cwd=tmpdir)
            if cerr:
                base["stderr"] = cerr
                return base
            if timed:
                base["timed_out"] = True
                return base
            # Run
            stdout, stderr, timed = _run(["java", "-cp", tmpdir, class_name], cwd=tmpdir)
            base.update({"stdout": stdout, "stderr": stderr, "timed_out": timed})
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        return base

    # ── C ────────────────────────────────────────────────────────────────────
    if language == "C":
        if not _check_runtime("gcc"):
            base["runtime_missing"] = True
            base["missing_name"] = "GCC (gcc)"
            return base
        tmpdir = tempfile.mkdtemp()
        try:
            src = os.path.join(tmpdir, "main.c")
            out = os.path.join(tmpdir, "main.exe" if os.name == "nt" else "main")
            with open(src, "w", encoding="utf-8") as f:
                f.write(code)
            cout, cerr, timed = _run(["gcc", src, "-o", out], cwd=tmpdir)
            if cerr:
                base["stderr"] = cerr
                return base
            if timed:
                base["timed_out"] = True
                return base
            stdout, stderr, timed = _run([out], cwd=tmpdir)
            base.update({"stdout": stdout, "stderr": stderr, "timed_out": timed})
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        return base

    # ── C++ ──────────────────────────────────────────────────────────────────
    if language == "C++":
        compiler = "g++" if _check_runtime("g++") else None
        if not compiler:
            base["runtime_missing"] = True
            base["missing_name"] = "G++ (g++)"
            return base
        tmpdir = tempfile.mkdtemp()
        try:
            src = os.path.join(tmpdir, "main.cpp")
            out = os.path.join(tmpdir, "main.exe" if os.name == "nt" else "main")
            with open(src, "w", encoding="utf-8") as f:
                f.write(code)
            cout, cerr, timed = _run([compiler, src, "-o", out], cwd=tmpdir)
            if cerr:
                base["stderr"] = cerr
                return base
            if timed:
                base["timed_out"] = True
                return base
            stdout, stderr, timed = _run([out], cwd=tmpdir)
            base.update({"stdout": stdout, "stderr": stderr, "timed_out": timed})
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
        return base

    # ── HTML / CSS — no execution, handled in app UI ─────────────────────────
    if language in ("HTML", "CSS"):
        base["not_supported"] = True
        return base

    # ── All other languages (Python, JS) ──────────────────────────────────────
    # Check runtime
    runtime_map = {
        "Python":     "python",
        "JavaScript": "node",
    }
    runtime = runtime_map.get(language)
    if runtime and not _check_runtime(runtime):
        base["runtime_missing"] = True
        base["missing_name"] = f"{language} runtime ({runtime})"
        return base

    with tempfile.NamedTemporaryFile(suffix=ext, mode="w", delete=False, encoding="utf-8") as tmp:
        tmp.write(code)
        tmp_path = tmp.name

    try:
        cmd = cmd_fn(tmp_path)
        stdout, stderr, timed = _run(cmd)
        base.update({"stdout": stdout, "stderr": stderr, "timed_out": timed})
    finally:
        try:
            os.unlink(tmp_path)
        except Exception:
            pass

    return base
