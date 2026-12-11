# Launch audio cues

The music edit uses seconds 1.00 through 39.00 of the supplied MP3. The score dips under “Mayor Bong found. eLGU activated.” from 2.05 to 4.64 seconds. Service transition sounds align with the requested starts at 9, 13, 17, 20 and 24 seconds. The finale fades out to the photo hold.

| Start | End | Scene | On screen |
| ---: | ---: | --- | --- |
| 0.00 s | 5.23 s | Activation acknowledgement | Opening voice cue and illuminated municipal seal |
| 5.23 s | 9.00 s | eLGU services activated | Launch title beside the 3D seal |
| 9.00 s | 12.00 s | eLCR | Civil registration screen |
| 12.00 s | 13.00 s | Seal interlude | Centered seal and lightning |
| 13.00 s | 16.00 s | BPCO | Building permit screens |
| 16.00 s | 17.00 s | Seal interlude | Centered seal and lightning |
| 17.00 s | 19.00 s | eCedula | Community Tax Certificate illustration |
| 19.00 s | 20.00 s | Seal interlude | Centered seal and lightning |
| 20.00 s | 24.00 s | eNews | Municipal news page and three photo galleries |
| 24.00 s | 28.00 s | eGOVpay | Government payment gateway screen |
| 28.00 s | 34.13 s | Five-service overview | Five service wordmarks around the seal |
| 34.13 s | 38.00 s | Welcome to Digital Sablayan | Official marks and finale photo hold |

The stereo 48 kHz PCM16 master measures -15.00 LUFS integrated and -6.11 dBTP. The MP4 exports carry AAC audio. Standby uses a separate 30-second ambience loop. The live player uses the same master WAV as the rendered video.

The source filename, in-point and frame-accurate visual cue positions are in `assets/audio/launch-edit.json`. Rebuild the mix with `scripts/produce_audio.py`. The individual music, voice, scanner, confirmation, transition, energy and finale stems are in `output/audio/stems/`.
