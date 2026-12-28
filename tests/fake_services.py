"""Stand-ins for Groq, Exa, Tavily and the AVeriTeC download, speaking their response shapes."""
import json
import re

import httpx

LABELS = ["Supported", "Refuted", "Conflicting Evidence/Cherrypicking", "Not Enough Evidence"]
CLAIMS = [{"claim": f"Invented town {name} opened a new library this year.", "label": label,
           "claim_date": "5-3-2021", "fact_checking_article": "https://checker.example/a"}
          for name, label in zip(["Alder", "Birch", "Cedar", "Dogwood"], LABELS)]


def handler(request: httpx.Request) -> httpx.Response:
    host = request.url.host
    if host == "huggingface.co":
        return httpx.Response(200, json=CLAIMS)
    if host in ("api.tavily.com", "api.exa.ai"):
        town = re.search(r"town (\w+)", json.loads(request.content)["query"]).group(1)
        key = "highlights" if host == "api.exa.ai" else "content"
        wrap = (lambda t: [t]) if key == "highlights" else str
        return httpx.Response(200, json={"results": [
            {"url": "https://one.example/a", "title": "One", key: wrap(f"The mayor of {town} cut the ribbon on Tuesday as residents queued outside the new reading rooms.")},
            {"url": "https://two.example/b", "title": "Two", key: wrap(f"Council accounts published this spring list building costs and an opening date for {town} library.")},
        ]})
    body = json.loads(request.content)
    user = body["messages"][1]["content"]
    if body["response_format"]["json_schema"]["name"] == "split":
        claim = re.search(r"<claim>(.*)</claim>", user, re.S).group(1)
        answer = {"subclaims": [{"text": claim, "query": claim}]}
    else:
        judgments = [{"passage_id": pid, "stance": "supports", "quote": " ".join(text.split()[2:10])}
                     for pid, text in re.findall(r'<passage id="(.*?)">(.*?)</passage>', user, re.S)]
        answer = {"judgments": judgments}
    return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})


def client() -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))
