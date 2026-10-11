#!/usr/bin/env python3
"""Compile/inspect controls and launch recipes; does not mark them qualified."""
import argparse
import json
from pathlib import Path
from compact_controls import encode_profile,decode_profile,MAX_BYTES as PROFILE_MAX
from launch_recipes import encode_recipe,decode_recipe,MAX_BYTES as RECIPE_MAX

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind',choices=('controls','recipe','inspect'))
    parser.add_argument('input',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.kind=='inspect':
        with args.input.open('rb') as stream:blob=stream.read(max(PROFILE_MAX,RECIPE_MAX)+1)
        if blob[:4]==b'SDCP':result=decode_profile(blob)
        elif blob[:4]==b'SDLR':result=decode_recipe(blob)
        else:raise SystemExit('Unknown container')
        print(json.dumps(result,indent=2));return
    if args.output is None:parser.error('--output required for compilation')
    if args.input.stat().st_size>131072:raise SystemExit('Authoring file too large')
    value=json.loads(args.input.read_text())
    encode,decode=(encode_profile,decode_profile) if args.kind=='controls' else (encode_recipe,decode_recipe)
    blob=encode(value);decode(blob)
    if args.output.resolve()==args.input.resolve():raise SystemExit('Output must not overwrite authoring source')
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_bytes(blob)
    print(f'Compiled and verified {len(blob)} bytes: {args.output}')

if __name__=='__main__':main()
