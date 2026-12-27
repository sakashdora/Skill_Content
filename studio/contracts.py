"""Public stage result contracts. Additional fields support new providers."""
FIELDS = {
    "profile":{"brand":"object"},
    "assets":{"items":"array","duplicates":"array"},
    "research":{"sources":"array","issues":"array"},
    "expertise":{"brief":"object","claims":"array","conflicts":"array","source_ids":"array","missing_evidence":"array"},
    "strategy":{"ideas":"array","selected":"object","format":"string"},
    "hooks":{"selected":"object","variations":"array","by_concept":"object"},
    "script":{"title":"string","scenes":"array","format":"string","duration":"number"},
    "direction":{"shots":"array","palette":"array","storyboard":"array"},
    "visuals":{"scenes":"array","palette":"array","usage":"object"},
    "audio":{"duration":"number","has_audio":"boolean","used_assets":"array","cues":"array"},
    "motion":{"scenes":"array","width":"integer","height":"integer","fps":"number","frames":"integer","timeline":"string"},
    "captions":{"cues":"array","srt":"string","vtt":"string"},
    "edit":{"preview":"string","cover":"string","width":"integer","height":"integer","fps":"number","duration":"number","frames":"integer","used_assets":"array"},
    "qa":{"passed":"boolean","score":"number","issues":"array","report":"string"},
    "revision":{"action":"string","overrides":"object","changes":"array"},
    "approval":{"eligible":"boolean","package":"string","files":"object","package_sha256":"string"},
    "export":{"archive":"string","outputs":"object","decision":"object"},
    "performance":{"post_count":"integer","metrics":"object"},
}

TYPES = {"string":(str,), "array":(list,tuple), "object":(dict,), "number":(int,float), "boolean":(bool,), "integer":(int,)}


def validate(stage,value):
    if not isinstance(value,dict):
        raise ValueError(f"{stage} requires a JSON object result")
    for key,kind in FIELDS[stage].items():
        if type(value.get(key)) not in TYPES[kind]:
            raise ValueError(f"{stage}.{key} must be a JSON {kind}")
