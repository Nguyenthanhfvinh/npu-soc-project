import urllib.request,json,importlib.util
revision='cd3153de2783abd3d03d0595e6c4b32413c62f14'
url=f'https://api.github.com/repos/pulp-platform/opentitan_peripherals/git/trees/{revision}?recursive=1'
req=urllib.request.Request(url,headers={'User-Agent':'npu-soc-verification'})
data=json.load(urllib.request.urlopen(req))
for row in data['tree']:
 p=row['path']
 if 'rv_plic' in p or p.endswith('Bender.yml'):print(p)
for name in ['mako','hjson','yaml','jinja2']:print(name,importlib.util.find_spec(name))
