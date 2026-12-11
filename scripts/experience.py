#!/usr/bin/env python3
"""Experience a Gem: publish ONLY founder-approved recordings.

The repository is public, so real voices, names and unapproved transcripts
never go into git until the founder approves them. Everything in progress
lives in experience-dev/ (ignored by git, kept on the founder's machine):

  experience-dev/manifest.json   every recording, approved or not
  experience-dev/audio/          original audio files
  experience-dev/photos/         optional photographs

  python3 scripts/experience.py build   copy approved recordings into public/experience/
                                        and write public/experience/manifest.json
  python3 scripts/experience.py check   fail if public/experience/ holds anything that
                                        is not an approved, complete recording

A recording is published only when ALL of these are true:
  status == "approved", approvedBy and approvedOn filled in,
  a known category, an English AND Spanish title and transcript,
  and, if it has a photo, English and Spanish alternative text.
Published files are renamed to the recording ID, so no contributor's name
appears in a public file path.

The homepage section stays hidden while the public manifest is empty.
"""
import json, os, shutil, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEV = os.path.join(ROOT, "experience-dev")
PUB = os.path.join(ROOT, "public", "experience")
CATS = ["comfort", "routine", "who-i-am", "moment", "music", "their-voice"]
PUBLIC_FIELDS = ["id", "category", "title", "file", "language", "duration", "photoPosition", "photoIllustrative",
                 "transcript", "photo", "photoAlt", "status", "order"]


def problems(r):
    out = []
    if r.get("status") != "approved":
        return ["not approved"]
    if not r.get("approvedBy") or not r.get("approvedOn"):
        out.append("approval has no name or date")
    if r.get("category") not in CATS:
        out.append("unknown category %r" % r.get("category"))
    for lang in ("en", "es"):
        if not (r.get("title") or {}).get(lang, "").strip():
            out.append("no %s title" % lang)
        if not (r.get("transcript") or {}).get(lang, "").strip():
            out.append("no %s transcript" % lang)
        if r.get("photo") and not (r.get("photoAlt") or {}).get(lang, "").strip():
            out.append("photo has no %s alternative text" % lang)
    if r.get("language") not in ("en", "es"):
        out.append("recording language not confirmed")
    return out


def build():
    m = json.load(open(os.path.join(DEV, "manifest.json"), encoding="utf-8"))
    for sub in ("audio", "photos"):
        d = os.path.join(PUB, sub)
        if os.path.isdir(d):
            shutil.rmtree(d)          # start clean: a withdrawn recording disappears
    out, held = [], []
    for r in m["recordings"]:
        why = problems(r)
        if why:
            held.append((r["id"], why)); continue
        ext = os.path.splitext(r["source"])[1].lower()
        dst = "audio/%s%s" % (r["id"], ext)
        os.makedirs(os.path.join(PUB, "audio"), exist_ok=True)
        shutil.copyfile(os.path.join(DEV, "audio", r["source"]), os.path.join(PUB, dst))
        pub = {k: r.get(k) for k in PUBLIC_FIELDS}
        pub["file"] = "/experience/" + dst
        if r.get("photo"):
            pext = os.path.splitext(r["photo"])[1].lower()
            pdst = "photos/%s%s" % (r["id"], pext)
            os.makedirs(os.path.join(PUB, "photos"), exist_ok=True)
            shutil.copyfile(os.path.join(DEV, "photos", r["photo"]), os.path.join(PUB, pdst))
            pub["photo"] = "/experience/" + pdst
        out.append(pub)
    out.sort(key=lambda x: (CATS.index(x["category"]), x.get("order") or 0))
    os.makedirs(PUB, exist_ok=True)
    json.dump({"version": 1, "recordings": out},
              open(os.path.join(PUB, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("published %d, held back %d" % (len(out), len(held)))
    for i, why in held:
        print("  held", i, "-", "; ".join(why))


def check():
    m = json.load(open(os.path.join(PUB, "manifest.json"), encoding="utf-8"))
    bad, listed = [], set()
    for r in m.get("recordings", []):
        bad += ["%s: %s" % (r.get("id"), w) for w in problems(dict(r, approvedBy="x", approvedOn="x"))]
        for k in ("file", "photo"):
            if r.get(k):
                listed.add(r[k])
                if not os.path.isfile(os.path.join(ROOT, "public", r[k].lstrip("/"))):
                    bad.append("%s: missing %s" % (r.get("id"), r[k]))
    for sub in ("audio", "photos"):
        d = os.path.join(PUB, sub)
        for f in (os.listdir(d) if os.path.isdir(d) else []):
            if "/experience/%s/%s" % (sub, f) not in listed:
                bad.append("stray file not in the approved manifest: public/experience/%s/%s" % (sub, f))
    for b in bad:
        print("  ", b)
    print("ok: %d approved recording(s)" % len(m.get("recordings", [])) if not bad else "FAILED")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    {"build": build, "check": check}.get(sys.argv[1] if len(sys.argv) > 1 else "check", check)()
