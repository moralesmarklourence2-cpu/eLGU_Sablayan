# Sablayan launch verification

Verified on December 10, 2026. Both exports contain the revised soundtrack cues, all five service panels and the illuminated 3D Sablayan seal.

| Export | Frame size | Frames | Video duration | Audio |
| --- | --- | ---: | ---: | --- |
| eLGU_Sablayan_Digital_Launch_1080p.mp4 | 1920 × 1080 | 1140 | 38.000 s | AAC, 48000 Hz, 2 channels |
| eLGU_Sablayan_Digital_Launch_Seal_4K.mp4 | 3840 × 2160 | 1140 | 38.000 s | AAC, 48000 Hz, 2 channels |

HyperFrames rendered the 1080p master at 30 fps. The 4K export uses Lanczos upscaling. The final hold image was decoded from the closing 4K video frame.

## Picture and audio

Frame checks on the 1080p export confirmed the first and last frame for each of the five service slots. The service preview in output/stills/service-preview.jpg uses frames decoded from that export. The stereo WAV measures −15.00 LUFS integrated and −6.11 dBTP. The project tests compare source music to the live master during each service and verify the embedded audio in both MP4s.

## Activation

All 12 project tests passed. On December 9, a separate headless rehearsal exercised the main application loop using a simulated presenter and audio device. After arming, a 50% reading stayed on standby and a 51% reading played the actual first video frame and invoked audio playback once. The offline MediaPipe model also ran on a blank frame.

A live presenter, venue camera, sound system and stage display still require an on-site rehearsal.
