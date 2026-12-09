from html.parser import HTMLParser
import httpx


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.links.append(href)


resp = httpx.get("https://combed.github.io/", timeout=15.0, follow_redirects=True)
print("Homepage:", resp.status_code)
parser = LinkParser()
parser.feed(resp.text)
for link in parser.links:
    if any(k in link.lower() for k in ("csv", "hdf", "h5", "zip", "tar", "download", "drive", "dropbox", "github", "iiitd")):
        print("LINK:", link)
