"""Read official upstream metadata; does not install or execute downloads."""
import json
import urllib.request

urls = {
    "openroad_release": "https://api.github.com/repos/Precision-Innovations/OpenROAD/releases/latest",
    "orfs_commit": "https://api.github.com/repos/The-OpenROAD-Project/OpenROAD-flow-scripts/commits/master",
    "openroad_downloads": "https://vaultlink.precisioninno.com/",
    "older_releases": "https://api.github.com/repos/Precision-Innovations/OpenROAD/releases?per_page=8",
    "platform_contents": "https://api.github.com/repos/The-OpenROAD-Project/OpenROAD-flow-scripts/contents/flow/platforms/nangate45?ref=7bf5a814e47c54ec6c64692b464d398184d99891",
}
for name, url in urls.items():
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "npu-asic-bringup"})
        with urllib.request.urlopen(req, timeout=45) as response:
            data = response.read()
        if name == "openroad_release":
            obj = json.loads(data)
            print(json.dumps({"name": name, "tag": obj.get("tag_name"), "assets": [
                {"name": a["name"], "url": a["browser_download_url"]}
                for a in obj.get("assets", [])]}))
        elif name == "orfs_commit":
            print(json.dumps({"name": name, "commit": json.loads(data)["sha"]}))
        elif name == "platform_contents":
            print(json.dumps([o["name"] for o in json.loads(data)]))
        elif name == "older_releases":
            for obj in json.loads(data):
                print(json.dumps({"tag": obj.get("tag_name"), "assets": [
                    {"name": a["name"], "url": a["browser_download_url"]}
                    for a in obj.get("assets", [])]}))
        else:
            print(data.decode()[:12000])
    except Exception as exc:
        print(json.dumps({"name": name, "error": str(exc)}))
