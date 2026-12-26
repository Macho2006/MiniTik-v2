from pathlib import Path
import re
import shutil
import time

path = Path("static/video_editor.js")

if not path.exists():
    raise SystemExit("STOP: static/video_editor.js was not found.")

source = path.read_text()

required = [
    "Video cover</h3>",
    "const coverPreview = editor.querySelector('#cover-preview');",
    "async function exportVideo()",
    "await waitForSeek(start);",
    "stream = video.captureStream();",
    "function clearPreview()",
]

for item in required:
    if item not in source:
        raise SystemExit(
            "STOP: Required editor section not found:\n" + item +
            "\nNo file was changed."
        )

if "minitik-original-volume" in source or "minitik-audio-mixer" in source:
    raise SystemExit(
        "STOP: Audio Studio appears to be installed already. "
        "No file was changed."
    )

updated = source

# --------------------------------------------------
# 1. Add the Audio Studio interface before Video cover
# --------------------------------------------------

heading = "Video cover</h3>"
heading_position = updated.find(heading)

if updated.find(heading, heading_position + 1) != -1:
    raise SystemExit("STOP: Multiple Video cover headings found.")

div_start = updated.rfind("<div", 0, heading_position)

if div_start == -1 or heading_position - div_start > 500:
    raise SystemExit("STOP: Could not safely locate the Video cover panel.")

audio_panel = r'''
        <div id="minitik-audio-mixer" style="margin-top:14px;padding:15px;background:#181818;border-radius:12px;">
            <h3 style="margin:0 0 14px;">Audio Studio</h3>

            <div style="margin-bottom:16px;">
                <label for="minitik-original-volume" style="display:block;margin-bottom:8px;">
                    Original video sound:
                    <strong id="minitik-original-volume-label">100%</strong>
                </label>
                <input id="minitik-original-volume" type="range" min="0" max="100" value="100" style="width:100%;">
            </div>

            <div style="border-top:1px solid #383838;padding-top:14px;">
                <label for="minitik-music-file" style="display:block;margin-bottom:8px;font-weight:600;">
                    Add music or sound
                </label>
                <input id="minitik-music-file" type="file" accept="audio/*" style="width:100%;">

                <p id="minitik-music-name" style="font-size:13px;color:#bbb;margin:8px 0 14px;">
                    No music selected
                </p>

                <label for="minitik-music-volume" style="display:block;margin-bottom:8px;">
                    Added music volume:
                    <strong id="minitik-music-volume-label">65%</strong>
                </label>
                <input id="minitik-music-volume" type="range" min="0" max="100" value="65" style="width:100%;">
            </div>

            <p id="minitik-audio-status" style="font-size:12px;color:#aaa;margin:12px 0 0;">
                Original sound and added music can play together.
            </p>
        </div>
'''

updated = updated[:div_start] + audio_panel + updated[div_start:]

# --------------------------------------------------
# 2. Add Audio Studio controls and audio functions
# --------------------------------------------------

anchor = "const coverPreview = editor.querySelector('#cover-preview');"

audio_code = r'''

    // MiniTik Audio Studio
    const originalVolume = editor.querySelector('#minitik-original-volume');
    const originalVolumeLabel = editor.querySelector('#minitik-original-volume-label');
    const musicFileInput = editor.querySelector('#minitik-music-file');
    const musicName = editor.querySelector('#minitik-music-name');
    const musicVolume = editor.querySelector('#minitik-music-volume');
    const musicVolumeLabel = editor.querySelector('#minitik-music-volume-label');
    const audioStatus = editor.querySelector('#minitik-audio-status');

    let audioContext = null;
    let videoAudioSource = null;
    let musicAudio = null;
    let musicAudioSource = null;
    let originalGain = null;
    let musicGain = null;
    let audioMixDestination = null;
    let musicUrl = null;
    let musicSelected = false;

    function setupAudioGraph() {
        if (audioContext) return;

        const AudioContextClass =
            window.AudioContext || window.webkitAudioContext;

        if (!AudioContextClass) {
            throw new Error('This browser does not support audio mixing.');
        }

        const context = new AudioContextClass();

        try {
            const videoSource = context.createMediaElementSource(video);
            const originalControl = context.createGain();

            const musicElement = new Audio();
            musicElement.loop = true;
            musicElement.preload = 'auto';

            const musicSource =
                context.createMediaElementSource(musicElement);

            const musicControl = context.createGain();
            const destination = context.createMediaStreamDestination();

            originalControl.gain.value =
                Number(originalVolume.value) / 100;

            musicControl.gain.value =
                Number(musicVolume.value) / 100;

            videoSource.connect(originalControl);
            originalControl.connect(context.destination);
            originalControl.connect(destination);

            musicSource.connect(musicControl);
            musicControl.connect(context.destination);
            musicControl.connect(destination);

            audioContext = context;
            videoAudioSource = videoSource;
            originalGain = originalControl;
            musicAudio = musicElement;
            musicAudioSource = musicSource;
            musicGain = musicControl;
            audioMixDestination = destination;

        } catch (error) {
            context.close();
            throw error;
        }
    }

    originalVolume.addEventListener('input', function () {
        const value = Number(originalVolume.value);
        originalVolumeLabel.textContent = value + '%';

        if (originalGain) {
            originalGain.gain.value = value / 100;
        }
    });

    musicVolume.addEventListener('input', function () {
        const value = Number(musicVolume.value);
        musicVolumeLabel.textContent = value + '%';

        if (musicGain) {
            musicGain.gain.value = value / 100;
        }
    });

    musicFileInput.addEventListener('change', function () {
        const file = musicFileInput.files && musicFileInput.files[0];

        if (!file) return;

        if (!file.type.startsWith('audio/')) {
            musicFileInput.value = '';
            audioStatus.textContent = 'Please select a valid audio file.';
            return;
        }

        if (musicUrl) {
            URL.revokeObjectURL(musicUrl);
            musicUrl = null;
        }

        musicUrl = URL.createObjectURL(file);
        musicSelected = true;

        try {
            setupAudioGraph();
            musicAudio.src = musicUrl;
            musicAudio.load();

            musicName.textContent = file.name;
            audioStatus.textContent =
                'Music added. Play the video to hear both soundtracks.';
        } catch (error) {
            musicSelected = false;
            audioStatus.textContent = error.message;
        }
    });

    video.addEventListener('loadedmetadata', function () {
        try {
            setupAudioGraph();
        } catch (error) {
            audioStatus.textContent = error.message;
        }
    });

    video.addEventListener('play', function () {
        if (!audioContext) return;

        if (audioContext.state === 'suspended') {
            audioContext.resume().catch(function () {});
        }

        if (musicSelected && !exportedFileReady && musicAudio) {
            musicAudio.play().catch(function () {
                audioStatus.textContent =
                    'Tap play again if the added music does not start.';
            });
        }
    });

    video.addEventListener('pause', function () {
        if (musicAudio) {
            musicAudio.pause();
        }
    });
'''

updated = updated.replace(anchor, anchor + audio_code, 1)

# --------------------------------------------------
# 3. Reset music when the selected video is cleared
# --------------------------------------------------

clear_start = updated.index("function clearPreview()")
clear_end = updated.find("function getRecorderMimeType", clear_start)

if clear_end == -1:
    raise SystemExit("STOP: Could not locate the end of clearPreview().")

clear_section = updated[clear_start:clear_end]

if "video.pause();" not in clear_section:
    raise SystemExit("STOP: clearPreview() has no expected pause statement.")

clear_section = clear_section.replace(
    "video.pause();",
    """video.pause();

        if (musicAudio) {
            musicAudio.pause();
            musicAudio.removeAttribute('src');
            musicAudio.load();
        }

        if (musicUrl) {
            URL.revokeObjectURL(musicUrl);
            musicUrl = null;
        }

        musicSelected = false;
        musicFileInput.value = '';
        musicName.textContent = 'No music selected';
        audioStatus.textContent =
            'Original sound and added music can play together.';""",
    1
)

updated = updated[:clear_start] + clear_section + updated[clear_end:]

# --------------------------------------------------
# 4. Add the mixed audio track to the export stream
# --------------------------------------------------

export_start = updated.index("async function exportVideo()")
seek_anchor = "await waitForSeek(start);"
seek_position = updated.find(seek_anchor, export_start)

if seek_position == -1:
    raise SystemExit("STOP: Export seek point not found.")

capture_anchor = "stream = video.captureStream();"
capture_position = updated.find(capture_anchor, seek_position)

if capture_position == -1:
    raise SystemExit("STOP: Video capture point not found.")

replacement = """await waitForSeek(start);

        setupAudioGraph();

        if (audioContext.state === 'suspended') {
            await audioContext.resume();
        }

        stream = video.captureStream();

        // Replace captured audio with the combined Audio Studio mix.
        stream.getAudioTracks().forEach(function (track) {
            stream.removeTrack(track);
        });

        const mixedAudioTrack =
            audioMixDestination.stream.getAudioTracks()[0];

        if (mixedAudioTrack) {
            stream.addTrack(mixedAudioTrack);
        } else {
            throw new Error('Could not create the combined audio track.');
        }"""

updated = updated[:seek_position] + replacement + updated[capture_position + len(capture_anchor):]

# --------------------------------------------------
# 5. Pause added music during export cleanup
# --------------------------------------------------

export_start = updated.index("async function exportVideo()")
catch_start = updated.find("} catch (error) {", export_start)
finally_start = updated.find("} finally {", catch_start)

if catch_start == -1 or finally_start == -1:
    raise SystemExit("STOP: Export catch/finally sections not found.")

catch_section = updated[catch_start:finally_start]

if "video.pause();" not in catch_section:
    raise SystemExit("STOP: Export catch pause point not found.")

catch_section = catch_section.replace(
    "video.pause();",
    """video.pause();

            if (musicAudio) {
                musicAudio.pause();
            }""",
    1
)

updated = updated[:catch_start] + catch_section + updated[finally_start:]

finally_start = updated.find("} finally {", export_start)

if finally_start == -1:
    raise SystemExit("STOP: Export finally section not found.")

finally_body = finally_start + len("} finally {")

updated = (
    updated[:finally_body]
    + """
            if (musicAudio) {
                musicAudio.pause();
            }
"""
    + updated[finally_body:]
)

# --------------------------------------------------
# 6. Final safety checks, backup, and save
# --------------------------------------------------

checks = [
    "id=\"minitik-audio-mixer\"",
    "minitik-original-volume",
    "minitik-music-file",
    "function setupAudioGraph()",
    "audioMixDestination.stream.getAudioTracks()[0]",
    "musicAudio.pause();",
]

for item in checks:
    if item not in updated:
        raise SystemExit(
            "STOP: Final safety check failed:\n" + item +
            "\nThe original file was not changed."
        )

if updated == source:
    raise SystemExit("STOP: No changes were produced.")

backup = path.with_name(
    "video_editor_before_audio_studio_" + str(int(time.time())) + ".js"
)

shutil.copy2(path, backup)
path.write_text(updated)

print("SUCCESS: Audio Studio installed.")
print("Backup:", backup)
print("Added original video volume control.")
print("Added separate music upload and volume control.")
print("Export now combines original sound and added music.")
