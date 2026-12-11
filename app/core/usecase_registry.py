from pathlib import Path
import yaml
class UseCaseRegistry:
    def __init__(self): self.usecases=self.discover()
    def discover(self):
        results=[]
        base=Path("usecases")
        if not base.exists(): return results
        for item in base.iterdir():
            mf=item/"metadata.yml"
            if mf.exists(): results.append(yaml.safe_load(open(mf)))
        return sorted(results,key=lambda x:x["title"])
registry=UseCaseRegistry()
