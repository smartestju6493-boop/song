"""
LyricFlow AI - Standard MIDI File (SMF Type 1) Exporter
Encodes multi-track song events into binary .mid format without external dependencies.
"""

import struct
from typing import List, Dict, Any

from traditional_theory import GM_PROGRAMS as _GUGAK_PROGRAMS
from fusion_genres import GM_PROGRAMS_MODERN

GM_PROGRAMS = {**_GUGAK_PROGRAMS, **GM_PROGRAMS_MODERN}

def encode_variable_length(value: int) -> bytes:
    """Encode an integer into MIDI variable-length quantity."""
    buffer = value & 0x7F
    bytes_arr = bytearray()
    while (value >> 7) > 0:
        value >>= 7
        bytes_arr.append((value & 0x7F) | 0x80)
    bytes_arr.reverse()
    bytes_arr.append(buffer)
    return bytes(bytes_arr)

class MidiFileBuilder:
    def __init__(self, ticks_per_beat: int = 480):
        self.ticks_per_beat = ticks_per_beat

    def build_midi_file(self, project_data: Dict[str, Any], version_key: str = "A") -> bytes:
        """
        Builds a Type 1 Standard MIDI File byte stream from project data.
        Channel 0: Lead (Melody)
        Channel 1: Chords (Piano/Keys)
        Channel 2: Bass
        Channel 9: Drums (Standard GM Drum Channel 10, 0-indexed is 9)
        """
        title = project_data.get("title", "LyricFlow AI")
        ver_data = project_data["versions"].get(version_key, list(project_data["versions"].values())[0])
        tracks_data = ver_data.get("tracks", {})
        # 국악 projects carry a tempo per version (each version has its own 장단 빠르기)
        bpm = ver_data.get("bpm", project_data.get("bpm", 95))
        
        # Microseconds per quarter note
        tempo_val = int(60_000_000 / max(30, min(300, bpm)))
        
        # Track 0: Conductor / Tempo track
        tempo_events = []
        # Meta event: Track name
        title_bytes = title.encode('utf-8', errors='ignore')
        tempo_events.append((0, b'\xFF\x03' + encode_variable_length(len(title_bytes)) + title_bytes))
        # Meta event: Set Tempo
        tempo_bytes = struct.pack(">I", tempo_val)[1:] # 3 bytes
        tempo_events.append((0, b'\xFF\x51\x03' + tempo_bytes))
        # Meta event: Time Signature (4/4)
        tempo_events.append((0, b'\xFF\x58\x04\x04\x02\x18\x08'))
        tempo_track_chunk = self._create_track_chunk(tempo_events)
        
        # Channel assignment for tracks
        channel_map = {
            "lead": (0, "Lead Vocal / Melody"),
            "chords": (1, "Keyboard / Chords"),
            "bass": (2, "Bass"),
            "drums": (9, "Drums (GM Percussion)"),
            "gugak": (3, "Korean Instrument"),
        }
        
        track_chunks = [tempo_track_chunk]

        # Notes that carry their own instrument (e.g. strings layered inside the
        # piano track) are written to extra tracks on free channels.
        layers: Dict[str, list] = {}
        main_notes: Dict[str, list] = {}
        for t_key in ["lead", "chords", "bass", "drums", "gugak"]:
            if t_key not in tracks_data:
                continue
            own = tracks_data[t_key].get("instrument")
            keep = []
            for n in tracks_data[t_key].get("notes", []):
                inst = n.get("inst")
                if inst and inst != own and t_key != "drums":
                    layers.setdefault(inst, []).append(n)
                else:
                    keep.append(n)
            main_notes[t_key] = keep

        for t_key in ["lead", "chords", "bass", "drums", "gugak"]:
            if t_key not in tracks_data:
                continue
            channel, trk_name = channel_map[t_key]
            notes = main_notes[t_key]
            
            track_events = []
            # Track Name
            track_events.append((0, b'\xFF\x03' + encode_variable_length(len(trk_name)) + trk_name.encode('utf-8')))
            
            # Program Change (Instrument)
            instrument = tracks_data[t_key].get("instrument")
            if tracks_data[t_key].get("name"):
                trk_name = tracks_data[t_key]["name"]
                track_events[0] = (0, b'\xFF\x03' + encode_variable_length(len(trk_name.encode('utf-8'))) + trk_name.encode('utf-8'))
            if instrument in GM_PROGRAMS and t_key != "drums":
                track_events.append((0, bytes([0xC0 | channel, GM_PROGRAMS[instrument]])))
            elif t_key == "lead":
                track_events.append((0, bytes([0xC0 | channel, 54]))) # Voice Oohs / Synth Lead
            elif t_key == "chords":
                track_events.append((0, bytes([0xC0 | channel, 0])))  # Acoustic Grand Piano
            elif t_key == "bass":
                track_events.append((0, bytes([0xC0 | channel, 33]))) # Electric Bass (finger)
            # Drums (Ch 10) needs no program change
            
            # Convert notes to Note-On and Note-Off events with absolute ticks
            raw_midi_events = []
            for n in notes:
                start_tick = int(n["time"] * self.ticks_per_beat)
                dur_tick = max(1, int(n["duration"] * self.ticks_per_beat))
                end_tick = start_tick + dur_tick
                pitch = max(0, min(127, int(n["pitch"])))
                vel = max(1, min(127, int(n.get("velocity", 80))))
                
                # Note On
                raw_midi_events.append((start_tick, 1, pitch, vel))
                # Note Off
                raw_midi_events.append((end_tick, 0, pitch, 0))
                
            # Sort events primarily by tick, note-off before note-on if at same tick
            raw_midi_events.sort(key=lambda x: (x[0], x[1]))
            
            for tick, ev_type, pitch, vel in raw_midi_events:
                status = (0x90 if ev_type == 1 else 0x80) | channel
                msg = bytes([status, pitch, vel])
                track_events.append((tick, msg))
                
            track_chunk = self._create_track_chunk(track_events)
            track_chunks.append(track_chunk)

        free_channels = [c for c in range(4, 16) if c != 9]
        for (inst, notes), channel in zip(sorted(layers.items()), free_channels):
            name = f"Layer · {inst}".encode("utf-8")
            track_events = [(0, b'\xFF\x03' + encode_variable_length(len(name)) + name)]
            track_events.append((0, bytes([0xC0 | channel, GM_PROGRAMS.get(inst, 48)])))
            raw = []
            for n in notes:
                start_tick = int(n["time"] * self.ticks_per_beat)
                end_tick = start_tick + max(1, int(n["duration"] * self.ticks_per_beat))
                pitch = max(0, min(127, int(n["pitch"])))
                vel = max(1, min(127, int(n.get("velocity", 80))))
                raw.append((start_tick, 1, pitch, vel))
                raw.append((end_tick, 0, pitch, 0))
            raw.sort(key=lambda x: (x[0], x[1]))
            for tick, ev_type, pitch, vel in raw:
                track_events.append((tick, bytes([(0x90 if ev_type == 1 else 0x80) | channel, pitch, vel])))
            track_chunks.append(self._create_track_chunk(track_events))
            
        # Header chunk: MThd
        # Format 1, num_tracks = len(track_chunks), division = ticks_per_beat
        num_tracks = len(track_chunks)
        header = b'MThd' + struct.pack(">IHHH", 6, 1, num_tracks, self.ticks_per_beat)
        
        return header + b''.join(track_chunks)

    def _create_track_chunk(self, absolute_events: List[Any]) -> bytes:
        """
        Converts absolute tick events into delta-tick events and bundles into MTrk chunk.
        """
        # Sort by absolute tick
        absolute_events.sort(key=lambda x: x[0])
        
        track_data = bytearray()
        last_tick = 0
        
        for tick, ev_bytes in absolute_events:
            delta = max(0, tick - last_tick)
            last_tick = tick
            track_data.extend(encode_variable_length(delta))
            track_data.extend(ev_bytes)
            
        # End of Track meta event: delta 0, FF 2F 00
        track_data.extend(encode_variable_length(0))
        track_data.extend(b'\xFF\x2F\x00')
        
        # MTrk chunk length
        chunk = b'MTrk' + struct.pack(">I", len(track_data)) + bytes(track_data)
        return chunk
