"""Bounce: a drum-grid sketch, rendered by the page as WAV, saved in the kit."""

import io
import json
import threading
import urllib.error
import urllib.request
import wave

import pytest

from kit.app import make_server
from kit.repo import Repo


def a_wav(seconds=0.5):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(44100)
        out.writeframes(b"\x01\x00\xff\xff" * int(44100 * seconds))
    return buffer.getvalue()


@pytest.fixture
def post(kit):
    Repo.init(kit, author="Test")
    server, state = make_server(kit)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    def send(data, name="Sketch 140bpm", token=state.token):
        request = urllib.request.Request(f"{base}/api/bounce?name={urllib.request.quote(name)}", data=data,
                                         method="POST", headers={"X-Kit-Token": token})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read())

    yield send
    server.shutdown()
    server.server_close()


def test_a_bounce_is_saved_in_sketches_never_over_another(post, kit):
    data = a_wav()
    status, answer = post(data)
    assert status == 200 and answer["path"] == "Sketches/Sketch 140bpm.wav"
    assert (kit / "Sketches" / "Sketch 140bpm.wav").read_bytes() == data
    status, answer = post(data)
    assert answer["path"] == "Sketches/Sketch 140bpm 2.wav"


def test_names_cannot_leave_the_folder(post, kit):
    status, answer = post(a_wav(), name="../../escape")
    assert status == 200 and answer["path"] == "Sketches/escape.wav"  # the slashes and dots are dropped
    assert not (kit.parent / "escape.wav").exists()


def test_only_real_wav_files_and_with_the_token(post, kit):
    assert post(b"RIFF" + b"\0" * 100)[0] == 400
    assert post(b"not audio at all" * 10)[0] == 400
    assert post(a_wav(), token="wrong")[0] == 403
    assert not (kit / "Sketches").exists() or not any((kit / "Sketches").iterdir())
