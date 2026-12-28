import argparse
import json
from pathlib import Path
import sys

from .editorial import candidates, intake, plan
from .storage import inside, locked, read, write

ROOT = Path(__file__).resolve().parent.parent


def initialize(project, topic=None):
    project.mkdir(parents=True,exist_ok=True)
    with locked(project):
        config = inside(project,"project.json")
        if not config.exists():
            cfg = read(ROOT/"templates/project.json")
            if topic:
                cfg["topic"] = topic
            write(config,cfg)
        for folder in ("inputs","references"):
            inside(project,folder).mkdir(exist_ok=True)
    return {"configuration":str(config)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Research and script calendar for creators")
    commands = parser.add_subparsers(dest="command",required=True)
    for name in ("setup","init","research","ideas","plan","produce","next"):
        sub = commands.add_parser(name)
        sub.add_argument("project",type=Path)
        if name in {"setup","init"}:
            sub.add_argument("--topic")
        if name in {"plan","produce"}:
            sub.add_argument("--days",type=int)
            sub.add_argument("--start-day",type=int,default=1)
    args = parser.parse_args(argv)
    project = args.project.resolve()
    if args.command in {"setup","init"}:
        result=initialize(project,args.topic)
    else:
        if not (project/"project.json").is_file():
            raise ValueError("Initialize the creator project with setup first")
        with locked(project):
            cfg = read(inside(project,"project.json"))
            if args.command in {"research","ideas"}:
                creator,evidence,refs = intake(project,cfg)
                result = {"profile":creator,"research":evidence,"references":refs,
                          "ideas":[{"topic":card["topic"],"fit":reason} for _,card,reason in candidates(project,cfg,creator,evidence)]}
            elif args.command == "next":
                history = inside(project,".studio/editorial-history.json")
                previous = read(history) if history.exists() else []
                result = plan(project,cfg,len(previous)+1,1,previous)
                write(history,previous+result["topics"])
            else:
                days = cfg.get("days",2) if args.days is None else args.days
                result = plan(project,cfg,args.start_day,days)
    print(json.dumps(result,indent=2,ensure_ascii=True))
    return 0


def entry():
    try:
        return main()
    except (ValueError,TypeError,KeyError,OSError,RuntimeError) as exc:
        print(f"Studio: {exc}",file=sys.stderr)
        return 1
