"""Local asset intelligence and deterministic FFmpeg production stages."""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import textwrap
from pathlib import Path

VIDEO = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
PICTURE = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
SOUND = {".wav", ".m4a", ".mp3", ".aac", ".flac", ".ogg", ".opus"}
KINDS = {"image", "video", "voice", "music", "sfx", "font", "logo", "document", "transcript"}


def inside(project, value):
    path = (project / value).resolve()
    try:
        path.relative_to(project.resolve())
    except ValueError:
        raise ValueError(f"Path outside project: {value}") from None
    return path


def relative(project, path):
    return path.resolve().relative_to(project.resolve()).as_posix()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")


def call(args, cwd=None, timeout=3600):
    tool = shutil.which(args[0])
    if not tool:
        raise RuntimeError(f"{args[0]} is required. Install FFmpeg including ffprobe and libass support.")
    result = subprocess.run([tool, *map(str, args[1:])], stdin=subprocess.DEVNULL,
                            capture_output=True, cwd=cwd, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{args[0]} failed: {result.stderr.decode('utf8','replace')[-2400:]}")
    return result


def ff(*args, cwd=None):
    return call(["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-y", *args], cwd)


def probe(path):
    return json.loads(call(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
                            "-show_format", "-show_streams", "-of", "json", path]).stdout)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def seconds(value):
    parts = value.replace(",", ".").split(":")
    return sum(float(v) * 60**i for i, v in enumerate(reversed(parts)))


def transcript(path, duration):
    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        cues = data.get("segments", data.get("cues", [])) if isinstance(data, dict) else data
    else:
        cues = []
        for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
            lines = block.splitlines()
            index = next((i for i,line in enumerate(lines) if "-->" in line), None)
            if index is not None:
                start, end = lines[index].split("-->")
                cues.append({"start":seconds(start.strip()), "end":seconds(end.strip().split()[0]),
                             "text":" ".join(lines[index+1:])})
    previous = 0
    clean = []
    for cue in cues:
        start,end = float(cue["start"]),float(cue["end"])
        body = str(cue["text"]).strip()
        if not (previous <= start < end <= duration + 0.15 and body):
            raise ValueError(f"Invalid transcript timing or text in {path.name}: {start}–{end}")
        item = {"start":start, "end":min(end,duration), "text":body}
        words = cue.get("words")
        if words:
            word_end = start
            for word in words:
                if not word_end <= float(word["start"]) < float(word["end"]) <= end + .01:
                    raise ValueError(f"Invalid word timing in {path.name}")
                word_end = float(word["end"])
            item["words"] = words
        clean.append(item)
        previous = end
    return clean


def inspect_av(path, stream_type, duration):
    if stream_type == "video":
        filt = "select='gt(scene,0.35)',metadata=print"
        options = ["-vf", filt, "-an"]
    else:
        options = ["-af", "silencedetect=noise=-40dB:d=0.35", "-vn"]
    log = call(["ffmpeg", "-nostdin", "-hide_banner", "-v", "info", "-protocol_whitelist",
                "file,pipe", "-i", path, *options, "-f", "null", "-"]).stderr.decode("utf8","replace")
    if stream_type == "video":
        return {"cuts_seconds": [float(v) for v in re.findall(r"pts_time:([0-9.]+)",log)]}
    starts = re.findall(r"silence_start: ([\d.]+)", log)
    ends = re.findall(r"silence_end: ([\d.]+)",log)
    return {"silence":[[float(a),float(b)] for a,b in zip(starts,ends)]}


def assets(project, cfg, inputs, out):
    ledger_path = inside(project,cfg.get("rights_file","inputs/rights.json"))
    ledger = json.loads(ledger_path.read_text(encoding="utf-8-sig")) if ledger_path.exists() else {}
    folders = cfg.get("folders",{})
    seen, checksums, items, duplicates = set(), {}, [], []
    for role, default in [("footage","raw/footage"),("audio","raw/audio"),("references","references")]:
        base = inside(project, folders.get(role,default))
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            key = relative(project,inside(project,path))
            if key in seen:
                continue
            seen.add(key)
            ext = path.suffix.lower()
            kind = ("video" if ext in VIDEO else "image" if ext in PICTURE else "voice" if ext in SOUND
                    else "font" if ext in {".ttf",".otf"} else "transcript" if ext in {".srt",".vtt"} else "document")
            rights = ledger.get(key,{})
            kind = rights.get("kind",kind)
            if kind not in KINDS:
                raise ValueError(f"Unknown asset kind {kind} for {key}")
            sha = digest(path)
            item = {"path":key, "kind":kind, "role":role, "sha256":sha, "bytes":path.stat().st_size,
                    "license":rights.get("license","unspecified"), "authorized":rights.get("authorized") is True
                    and bool(rights.get("license")), "tags":rights.get("tags",[]), "metadata":{}}
            if sha in checksums:
                duplicates.append([checksums[sha],key])
            else:
                checksums[sha] = key
            if ext in VIDEO | SOUND | PICTURE:
                metadata = probe(path)
                metadata["format"].pop("filename",None)
                item["metadata"] = metadata
                duration = float(metadata["format"].get("duration", 0))
                vids = [s for s in metadata["streams"] if s["codec_type"] == "video"]
                if vids:
                    w,h = vids[0]["width"],vids[0]["height"]
                    item["shape"] = "portrait" if h>w else "landscape" if w>h else "square"
                    item["short_edge"] = min(w,h)
                if cfg.get("analyze_media",True) and ext in VIDEO | SOUND and duration:
                    item.update(inspect_av(path, "video" if ext in VIDEO else "audio",duration))
                if kind in {"voice","video"} and duration and any(s.get("codec_type")=="audio" for s in metadata["streams"]):
                    candidates = [path.with_suffix(e) for e in (".json",".srt",".vtt")]
                    sidecar = next((p for p in candidates if p.is_file()),None)
                    if sidecar:
                        item["transcript"] = transcript(inside(project,sidecar), duration)
                    elif cfg.get("whisper_model"):
                        # Optional local-only transcription with a preinstalled model directory.
                        import faster_whisper
                        model = faster_whisper.WhisperModel(cfg["whisper_model"], device="cpu",
                                                            compute_type="int8", local_files_only=True)
                        segments,_ = model.transcribe(str(path),word_timestamps=True)
                        item["transcript"] = [{"start":s.start,"end":s.end,"text":s.text.strip(),
                                              "words":[{"word":w.word,"start":w.start,"end":w.end}
                                                       for w in (s.words or [])]} for s in segments]
            items.append(item)
    result = {"items":items, "duplicates":duplicates}
    dump(out/"manifest.json",result)
    return result


def geometry(cfg):
    ratio = str(cfg.get("aspect_ratio","9:16"))
    sizes = {"9:16":(720,1280),"16:9":(1280,720),"1:1":(960,960),"4:5":(864,1080)}
    if ratio not in sizes:
        raise ValueError(f"Unsupported aspect ratio {ratio}")
    w,h = sizes[ratio]
    w,h,fps = int(cfg.get("width",w)),int(cfg.get("height",h)),int(cfg.get("fps",24))
    if not (64 <= w <= 4096 and 64 <= h <= 4096 and w%2 == h%2 == 0 and 1 <= fps <= 120):
        raise ValueError("Render dimensions must be even and 64–4096; fps must be 1–120")
    return w,h,fps


def rgb(value):
    token = str(value).lstrip("#")
    if not re.fullmatch("[a-fA-F0-9]{6}",token):
        raise ValueError(f"Expected #RRGGBB, received {value}")
    return tuple(int(token[i:i+2],16) for i in (0,2,4))


def make_background(path, colors, index):
    # Low-frequency geometric art enlarges cleanly. The renderer overlays live type.
    w,h = 256,256
    dark, accent = [rgb(c) for c in colors[:2]]
    pixels = bytearray()
    for y in range(h):
        for x in range(w):
            u,v = x/w,y/h
            dist = math.hypot((u-.79)*1.2,v-.32-index%3*.055)
            ring = .07 if (dist + index*.023)% .104 < .004 else 0
            value = .14*max(0,1-dist) + ring
            pixels.extend(min(255,max(0,round(a*.48 + (b-a*.48)*value))) for a,b in zip(dark,accent))
    path.write_bytes(f"P6\n{w} {h}\n255\n".encode()+pixels)


def palette(cfg, inputs):
    colors = cfg.get("brand_colors") or inputs.get("direction",{}).get("palette") or ["#18293A","#80E4C1"]
    if isinstance(colors,dict):
        colors = list(colors.values())
    colors = list(colors)
    if len(colors) < 2:
        colors += ["#80E4C1"]
    for c in colors:
        rgb(c)
    return colors


def visuals(project,cfg,inputs,out):
    scenes = inputs["script"]["scenes"]
    library = [i for i in inputs["assets"]["items"] if i["kind"] in {"image","video"}
               and i["authorized"] and i["role"] != "references"]
    selected,uses = [],{}
    colors = palette(cfg,inputs)
    recipe_path = inside(project,cfg.get("edit_recipe","inputs/edit.json"))
    recipe = json.loads(recipe_path.read_text(encoding="utf-8-sig")) if recipe_path.exists() else {}
    settings = recipe.get("scenes",{})
    if not isinstance(settings,dict) or any(key not in {str(i+1) for i in range(len(scenes))} for key in settings):
        raise ValueError("Edit recipe scene keys must match one-based scene numbers")
    for index,s in enumerate(scenes):
        options = settings.get(str(index+1),{})
        approved_options = {"asset","in","speed","zoom","key_color","lower_third","bars","shape"}
        if not isinstance(options,dict) or set(options)-approved_options:
            raise ValueError(f"Unsupported edit option in scene {index+1}")
        explicit = options.get("asset")
        candidates = [a for a in library if not explicit or a["path"]==explicit]
        if explicit and not candidates:
            raise ValueError(f"Recipe asset needs a cleared, inventoried visual: {explicit}")
        for name,low,high in (("speed",.125,8),("zoom",1,3),("in",0,86400)):
            if name in options and not low <= float(options[name]) <= high:
                raise ValueError(f"Scene {index+1} {name} must fall between {low} and {high}")
        if options.get("key_color"):
            rgb(options["key_color"])
        words = set(re.findall(r"\w+",(str(s.get("visual",""))+" "+str(s.get("text",""))).casefold()))
        def rank(item):
            tags = set(re.findall(r"\w+"," ".join([Path(item["path"]).stem,*item["tags"]]).casefold()))
            return (len(words & tags), -uses.get(item["path"],0),item.get("short_edge",0))
        if candidates:
            best = max(candidates,key=rank)
            key = best["path"]
            uses[key] = uses.get(key,0)+1
            source_duration = float(best["metadata"]["format"].get("duration",0))
            source_in = float(options.get("in",0 if explicit else next(iter(best.get("cuts_seconds",[])),0)))
            if source_duration and source_in >= source_duration:
                raise ValueError(f"Scene {index+1} in point exceeds source duration")
            selected.append({"path":key,"kind":best["kind"],"original":True,
                             "in":source_in,"options":options})
        else:
            path = out/f"background-{index+1:03}.ppm"
            make_background(path, colors, index)
            selected.append({"path":relative(project,path),"kind":"image","original":False,"in":0,"options":options})
    return {"scenes":selected,"palette":colors,"usage":uses}

def audio(project,cfg,inputs,out):
    items = inputs["assets"]["items"]
    duration = float(inputs["script"]["duration"])
    available = [i for i in items if i["authorized"] and i["role"]!="references"]
    def pick(kind, setting, automatic=False):
        requested = cfg.get(setting)
        matches = [i for i in available if i["kind"]==kind or
                   (kind=="voice" and i["kind"]=="video" and (requested==i["path"] or i.get("transcript"))
                    and any(s.get("codec_type")=="audio" for s in i["metadata"]["streams"]))]
        if requested:
            found = next((i for i in matches if i["path"]==requested),None)
            if not found:
                raise ValueError(f"{setting} requires an authorized {kind} entry in the rights ledger")
            return found
        if automatic and len(matches)>1:
            raise ValueError(f"Choose one of the authorized {kind} assets with {setting}")
        return matches[0] if matches and automatic else None
    voice = pick("voice","voice_file",True)
    bed = pick("music","music_file")
    effect = pick("sfx","sfx_file")
    cues,used,tracks = [],[],[]
    source = "none"
    if voice:
        source = "recording"
        duration = float(voice["metadata"]["format"]["duration"])
        cues = voice.get("transcript",[])
        if not cues:
            raise ValueError("Voice recording needs a timed same-stem JSON, SRT or VTT transcript or a local Whisper model")
        tracks += ["-i",inside(project,voice["path"])]
        used.append(voice["path"])
    elif cfg.get("mode")=="audio-first":
        raise ValueError("Audio-first mode requires an authorized voice recording")
    elif cfg.get("tts"):
        # Each spoken cue is rendered separately so scene and caption boundaries follow speech.
        exe = shutil.which("espeak-ng") or shutil.which("espeak")
        windows_speech = shutil.which("powershell.exe") if os.name == "nt" else None
        if not exe and not windows_speech:
            raise RuntimeError("Local speech synthesis needs espeak-ng, Windows desktop speech, or a supplied recording")
        source = "local-tts"
        pieces = []
        duration = 0.
        for i,s in enumerate(inputs["script"]["scenes"]):
            wav = out/f"speech-{i:03}.wav"
            speech_text = out/f"speech-{i:03}.txt"
            speech_text.write_text(str(s["spoken"]),encoding="utf8")
            if exe:
                call([exe,"-v",str(cfg.get("voice") or cfg.get("language") or "en"),"-w",wav,"-f",speech_text])
            else:
                args = [windows_speech,"-NoProfile","-NonInteractive","-File",Path(__file__).with_name("speak.ps1"),
                        "-TextFile",speech_text,"-WaveFile",wav,"-Language",str(cfg.get("language") or "en")]
                if cfg.get("voice"):
                    args.extend(["-VoiceName",str(cfg["voice"])])
                call(args)
            length = float(probe(wav)["format"]["duration"])
            cues.append({"start":duration,"end":duration+length,"text":str(s["spoken"])})
            duration += length
            pieces.append("file '"+wav.name+"'")
        (out/"speech.txt").write_text("\n".join(pieces),encoding="utf8")
        ff("-f","concat","-safe","1","-i","speech.txt","-c:a","pcm_s16le","narration.wav",cwd=out)
        tracks += ["-i",out/"narration.wav"]
    voice_present = bool(tracks)
    if bed:
        tracks += ["-stream_loop","-1","-i",inside(project,bed["path"])]
        used.append(bed["path"])
    if effect:
        tracks += ["-i",inside(project,effect["path"])]
        used.append(effect["path"])
    result = {"path":None,"duration":duration,"source":source,"has_audio":bool(tracks),
              "cues":cues,"used_assets":used}
    if not tracks:
        return result
    rules, streams = [],[]
    if voice_present:
        processing = "highpass=f=70,afftdn=nf=-30,acompressor=threshold=0.15:ratio=2,loudnorm=I=-16:TP=-1.5:LRA=11"
        rules += [f"[0:a]{processing},aresample=48000,aformat=channel_layouts=stereo[v]"]
        streams.append("v")
    if bed:
        rules += [f"[{int(voice_present)}:a]aresample=48000,volume=0.18,atrim=duration={duration},"
                  f"afade=t=out:st={max(0,duration-.35)}:d=0.35[bed]"]
        if voice_present:
            rules += ["[v]asplit=2[main][side]", "[bed][side]sidechaincompress=threshold=0.03:ratio=5[duck]"]
            streams = ["main","duck"]
        else:
            streams.append("bed")
    if effect:
        start = float(cfg.get("sfx_at",0))
        if not 0 <= start < duration:
            raise ValueError("sfx_at must fall within the timeline")
        rules += [f"[{int(voice_present)+int(bool(bed))}:a]aresample=48000,volume=0.40,adelay={round(start*1000)}:all=1[fx]"]
        streams.append("fx")
    mix = "".join("["+s+"]" for s in streams)
    rules.append(mix+f"amix=inputs={len(streams)}:normalize=0,alimiter=limit=0.9,apad,atrim=duration={duration}[mix]")
    target = out/"mix.wav"
    ff(*tracks,"-filter_complex",";".join(rules),"-map","[mix]","-ar","48000","-ac","2","-c:a","pcm_s16le",target)
    if not probe(target)["streams"]:
        raise RuntimeError("Audio mix contains no streams")
    result["path"] = relative(project,target)
    return result


def motion(project,cfg,inputs,out):
    w,h,fps = geometry(cfg)
    script = inputs["script"]
    a = inputs["audio"]
    frames = max(1,round(a["duration"]*fps))
    scenes = []
    previous = 0
    if frames < len(script["scenes"]):
        raise ValueError("Timeline has fewer frames than scenes")
    cues = a.get("cues", [])
    aligned = len(cues) == len(script["scenes"]) and all(
        c["text"].strip() == s["spoken"].strip() for c,s in zip(cues,script["scenes"]))
    for i,s in enumerate(script["scenes"]):
        if a["source"]=="local-tts" or aligned:
            boundary = round(a["cues"][i]["end"]*fps)
        else:
            boundary = round(s["end"] / script["duration"] * frames)
        remaining = len(script["scenes"])-i-1
        stop = frames if remaining==0 else max(previous+1,min(frames-remaining,boundary))
        scenes.append({**s,"start_frame":previous,"end_frame":stop,"start":previous/fps,"end":stop/fps,
                       "asset":inputs["visuals"]["scenes"][i]})
        previous = stop
    data = {"width":w,"height":h,"fps":fps,"frames":frames,"scenes":scenes,"duration":frames/fps,
            "palette":inputs["visuals"]["palette"]}
    dump(out/"timeline.json",data)
    data["timeline"] = relative(project,out/"timeline.json")
    return data


def stamp(value, ms=True):
    total = round(value*(1000 if ms else 100))
    seconds, sub = divmod(total,1000 if ms else 100)
    minutes,seconds = divmod(seconds,60)
    hours,minutes = divmod(minutes,60)
    return (f"{hours:02}:{minutes:02}:{seconds:02},{sub:03}" if ms
            else f"{hours}:{minutes:02}:{seconds:02}.{sub:02}")


def captions(project,cfg,inputs,out):
    a,m = inputs["audio"],inputs["motion"]
    origin = "transcript" if a["cues"] else "script"
    cues = a["cues"] or [{"start":s["start"],"end":s["end"],"text":s["spoken"]} for s in m["scenes"] if s.get("spoken")]
    result = {"cues":cues,"language":cfg.get("language","en"),"origin":origin}
    result.update(subtitle_files(project,out,cues,"captions"))
    translations = {}
    translation_file = inside(project,"inputs/translations.json")
    if translation_file.is_file():
        localized = json.loads(translation_file.read_text(encoding="utf-8-sig"))
        for lang,lines in localized.items():
            if not re.fullmatch(r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*",lang):
                raise ValueError("Translations need a language tag such as en or pt-BR")
            if not isinstance(lines,list) or len(lines) != len(cues) or not all(isinstance(x,str) and x.strip() for x in lines):
                raise ValueError(f"Supply one translated line for each cue in {lang}")
            translated = [{"start":c["start"],"end":c["end"],"text":line} for c,line in zip(cues,lines)]
            translations[lang] = {**subtitle_files(project,out,translated,"captions-"+lang),"cues":translated}
    result["translations"] = translations
    return result


def subtitle_files(project,out,cues,basename):
    result = {}
    for kind in ("srt","vtt"):
        blocks = ["WEBVTT",""] if kind=="vtt" else []
        for i,c in enumerate(cues):
            start,end = stamp(c["start"]),stamp(c["end"])
            if kind=="vtt":
                start,end = start.replace(",","."),end.replace(",",".")
            else:
                blocks.append(str(i+1))
            blocks += [f"{start} --> {end}"," ".join(str(c["text"]).split()),""]
        dest = out/f"{basename}.{kind}"
        dest.write_text("\n".join(blocks)+"\n",encoding="utf8")
        result[kind] = relative(project,dest)
    return result


def ass_text(value):
    # Fullwidth braces and backslash keep supplied text literal under libass.
    return str(value).replace("\\","＼").replace("{","｛").replace("}","｝").replace("\n"," ")


def ass_color(value):
    r,g,b = rgb(value)
    return f"&H{b:02X}{g:02X}{r:02X}&"


def overlay(path, cfg, scene, cues, geometry_, colors, credit, ordinal):
    w,h,_ = geometry_
    scale = min(w,h)/720
    width = int(w*.82)
    margin = int(w*.09)
    center = int(h*.49)
    end = scene["end"]-scene["start"]
    font = str(cfg.get("font") or "Arial")
    if any(c in font for c in ",\n\r{}\\"):
        raise ValueError("font requires a plain installed font family name")
    sz = max(14,round(62*scale))
    cap_size = max(10,round(float(cfg.get("caption_size",32))*scale))
    txt = ass_text(scene.get("on_screen") or scene.get("text") or scene["spoken"])
    lines = textwrap.wrap(txt,width=max(7,int(width/(sz*.56)))) or [""]
    while len(lines)*sz*1.19 > h*.40 and sz>max(12,round(24*scale)):
        sz -= 1
        lines = textwrap.wrap(txt,width=max(7,int(width/(sz*.56))))
    if len(lines)*sz*1.19 > h*.40:
        raise ValueError(f"Scene {ordinal} has too much on-screen text for this frame; shorten its headline")
    text = r"\N".join(lines)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
ScaledBorderAndShadow: yes
WrapStyle: 2
[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Base,{font},{sz},&H00FFFFFF,&H00FFFFFF,&H00101820,&H00101820,0,0,0,0,100,100,0,0,1,0,0,4,{margin},{margin},0,1
[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    events = []
    def event(layer, start, stop, style, body):
        if stop > start:
            events.append(f"Dialogue: {layer},{stamp(start,False)},{stamp(stop,False)},Base,,0,0,0,,{{{style}}}{body}")
    color = ass_color(colors[1])
    # Vector rule, title rise, and lower third are independently editable components.
    accent_y = round(h*.20)
    event(0,0,end,fr"\an7\pos({margin},{accent_y})\1c{color}\p1",
          f"m 0 0 l {round(width*.15)} 0 {round(width*.15)} {max(2,int(scale*5))} 0 {max(2,int(scale*5))}")
    event(1,0,end,fr"\an7\pos({margin},{accent_y+round(20*scale)})\fs{max(10,round(23*scale))}\b1\1c{color}",
          ass_text(str(credit)[:48]))
    move = (fr"\move({margin},{center+round(16*scale)},{margin},{center},0,300)\fad(140,0)"
            if cfg.get("editing_intensity")!="still" else fr"\pos({margin},{center})")
    shadow = max(1,round(2*scale)) if scene.get("asset",{}).get("original") else 0
    event(1,0,end,fr"\an4{move}\b1\fs{sz}\shad{shadow}",text)
    options = scene.get("asset",{}).get("options",{})
    if options.get("shape"):
        shape = options["shape"]
        if shape not in {"diamond","square"}:
            raise ValueError("shape must be diamond or square")
        side = max(8,round(38*scale))
        half = side//2
        points = (f"m 0 {half} l {half} 0 {side} {half} {half} {side}" if shape=="diamond"
                  else f"m 0 0 l {side} 0 {side} {side} 0 {side}")
        event(1,0,end,fr"\an7\pos({w-margin-side},{accent_y})\1c{color}\fad(200,0)\p1",points)
    if options.get("lower_third"):
        label = ass_text(options["lower_third"])
        if len(label)>60:
            raise ValueError("lower_third requires 60 or fewer characters")
        event(2,0,end,fr"\an7\pos({margin},{round(h*.66)})\fs{max(10,round(24*scale))}\bord2\fad(200,0)",label)
    bars = options.get("bars",[])
    if bars and (not isinstance(bars,list) or len(bars)>3 or options.get("lower_third")):
        raise ValueError("Use up to three labeled percentage bars or one lower_third")
    bar_x = margin + round(width*.47)
    for index,bar in enumerate(bars):
        value = float(bar["percent"])
        if not 0 <= value <= 100 or not 0<len(str(bar["label"]))<=18:
            raise ValueError("Chart bars require a short label and percentage from 0 to 100")
        pos_y = round(h*(.62+index*.048))
        length = round(width*.35*value/100)
        thickness = max(2,round(h*.009))
        event(2,0,end,fr"\an4\pos({margin},{pos_y})\fs{max(10,round(22*scale))}\bord1",
              f"{ass_text(bar['label'])}  {value:g}%")
        event(2,0,end,fr"\an7\pos({bar_x},{pos_y-thickness//2})\1c{color}\fscx0\t(0,420,\fscx100)\p1",
              f"m 0 0 l {length} 0 {length} {thickness} 0 {thickness}")
    for c in cues:
        if str(c["text"]).strip().casefold() == txt.strip().casefold():
            continue
        start,stop = max(0,c["start"]-scene["start"]),min(end,c["end"]-scene["start"])
        body = ass_text(" ".join(str(c["text"]).split()))
        chunks = textwrap.wrap(body,width=max(12,int(width/(cap_size*.54))))
        if len(chunks)>3:
            # Distribute within the measured cue, preferring word timings when available.
            if c.get("words"):
                words = c["words"]
                for i in range(0,len(words),6):
                    group = words[i:i+6]
                    event(2,max(0,group[0]["start"]-scene["start"]),min(end,group[-1]["end"]-scene["start"]),
                          fr"\an2\pos({w//2},{int(h*.84)})\fs{cap_size}\bord2",
                          ass_text(" ".join(v["word"].strip() for v in group)))
                continue
            chunks = [chunks[i:i+2] for i in range(0,len(chunks),2)]
            for i,group in enumerate(chunks):
                position = c["start"]+(c["end"]-c["start"])*i/len(chunks)-scene["start"]
                finish = c["start"]+(c["end"]-c["start"])*(i+1)/len(chunks)-scene["start"]
                event(2,max(0,position),min(end,finish),fr"\an2\pos({w//2},{int(h*.84)})\fs{cap_size}\bord2",r"\N".join(group))
        else:
            event(2,start,stop,fr"\an2\pos({w//2},{int(h*.84)})\fs{cap_size}\bord2",r"\N".join(chunks))
    path.write_text(header+"\n".join(events)+"\n",encoding="utf8")

def edit(project,cfg,inputs,out):
    m,a,cc = inputs["motion"],inputs["audio"],inputs["captions"]
    w,h,fps = m["width"],m["height"],m["fps"]
    fmt = str(inputs["script"].get("format") or cfg.get("format") or "video").lower()
    slides, segments = [],[]
    used = list(a["used_assets"])
    for i,s in enumerate(m["scenes"]):
        frames = s["end_frame"]-s["start_frame"]
        key = f"scene-{i+1:03}"
        asset = s["asset"]
        if asset["original"] and asset["path"] not in used:
            used.append(asset["path"])
        image_input = asset["kind"] == "image"
        options = (["-loop","1","-framerate",fps] if image_input else ["-stream_loop","-1","-ss",asset.get("in",0)])
        overlay(out/(key+".ass"),cfg,s,cc["cues"] if cfg.get("burn_captions",True) else [],
                (w,h,fps),m["palette"],cfg.get("brand_name") or cfg.get("creator") or "",i+1)
        controls = asset.get("options",{})
        speed = float(controls.get("speed",1))
        vf = f"setpts=(PTS-STARTPTS)/{speed},fps={fps},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p"
        if controls.get("key_color"):
            key_color = "".join(f"{c:02X}" for c in rgb(controls["key_color"]))
            fill_color = "".join(f"{c:02X}" for c in rgb(m["palette"][0]))
            vf += (f",split[subject][base];[base]drawbox=color=0x{fill_color}:t=fill[back];"
                   f"[subject]chromakey=0x{key_color}:0.18:0.04[front];[back][front]overlay=format=yuv420")
        if asset["original"]:
            dim = float(cfg.get("footage_dim",.30))
            if not 0 <= dim <= 1:
                raise ValueError("footage_dim must be between 0 and 1")
            if dim:
                vf += f",drawbox=x=0:y=0:w=iw:h=ih:color=black@{dim}:t=fill"
        if "zoom" in controls:
            zoom = float(controls["zoom"])
            vf += f",zoompan=z='1+({zoom}-1)*on/{max(1,frames-1)}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={fps}"
        elif cfg.get("editing_intensity") in {"dynamic","high"} and image_input:
            vf += f",zoompan=z='1.015+0.035*on/{frames}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={w}x{h}:fps={fps}"
        vf += f",ass={key}.ass"
        segment = out/(key+".mp4")
        ff(*options,"-protocol_whitelist","file,pipe","-i",inside(project,asset["path"]),"-an",
           "-vf",vf,"-frames:v",frames,"-c:v","libx264","-preset","veryfast","-crf","18",
           "-bf","0","-threads",str(cfg.get("render_threads",2)),segment,cwd=out)
        segments.append("file '"+segment.name+"'")
        segments.append(f"duration {frames/fps:.9f}")
        if fmt in {"carousel","static","static post","static social media post","social media carousel"}:
            slide = out/(key+".png")
            _still(segment,slide,min(frames-1,round(fps*.45)),fps)
            slides.append(relative(project,slide))
    (out/"segments.txt").write_text("\n".join(segments),encoding="utf8")
    preview = out/"preview.mp4"
    sound = ["-i",inside(project,a["path"]),"-map","0:v:0","-map","1:a:0","-c:a","aac","-b:a","192k"] if a["path"] else ["-an"]
    ff("-f","concat","-safe",1,"-i","segments.txt",*sound,"-c:v","copy","-movflags","+faststart",
       "-t",f'{m["duration"]:.8f}',preview,cwd=out)
    streams = probe(preview)["streams"]
    vid = next(v for v in streams if v["codec_type"]=="video")
    if (vid["width"],vid["height"],int(vid["nb_frames"])) != (w,h,m["frames"]):
        raise RuntimeError("Rendered video geometry or frame count does not match the edit timeline")
    cover = out/"cover.png"
    _still(preview,cover,min(m["scenes"][0]["end_frame"]-1,round(fps*.5)),fps)
    if not cover.stat().st_size:
        raise RuntimeError("No cover frame produced")
    return {"preview":relative(project,preview),"cover":relative(project,cover),"width":w,"height":h,
            "fps":fps,"duration":m["duration"],"frames":m["frames"],"format":fmt,"slides":slides,
            "used_assets":used,"timeline":m["timeline"]}


def _still(video, target, frame, fps):
    ff("-ss",f"{frame/fps:.8f}","-i",video,"-frames:v","1","-threads","1",target)


def run(stage, project, config, inputs, out):
    handlers = {"assets":assets,"visuals":visuals,"audio":audio,"motion":motion,"captions":captions,"edit":edit}
    out.mkdir(parents=True,exist_ok=True)
    return handlers[stage](project.resolve(),config,inputs,out.resolve())
