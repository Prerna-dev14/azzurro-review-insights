from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import csv, hashlib, io, json, sqlite3

ROOT = Path(__file__).parent
DB = ROOT / "data" / "reviews.db"
STATIC = ROOT / "static"
PROPERTIES = ["Olympic Hotel Paddington", "Potts Point", "Central Sydney", "Darling Harbour"]
TOPICS = {
    "Cleanliness": ["clean", "dirty", "stain", "smell", "bathroom", "hygiene"],
    "Check-in": ["check in", "check-in", "checkin", "arrival", "key", "access", "entry"],
    "Staff": ["staff", "reception", "receptionist", "host", "helpful", "rude", "service"],
    "Noise": ["noise", "noisy", "loud", "quiet", "street", "thin walls"],
    "Facilities": ["facility", "facilities", "wifi", "wi-fi", "kitchen", "laundry", "lift", "elevator", "air conditioning"],
    "Location": ["location", "station", "walk", "transport", "central", "area", "near"],
    "Room condition": ["room", "bed", "mattress", "shower", "small", "spacious", "renovated"],
    "Value": ["value", "price", "expensive", "cheap", "cost", "worth"],
}
POS = ["great", "excellent", "love", "lovely", "clean", "comfortable", "friendly", "helpful", "perfect", "convenient", "quiet", "spacious", "recommend", "good", "wonderful", "easy"]
NEG = ["bad", "poor", "dirty", "noise", "noisy", "rude", "broken", "small", "uncomfortable", "disappoint", "issue", "problem", "expensive", "smell", "difficult", "slow"]

def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS reviews (
      id INTEGER PRIMARY KEY, property TEXT NOT NULL, review_date TEXT NOT NULL,
      rating REAL NOT NULL, title TEXT DEFAULT '', positive_text TEXT DEFAULT '', negative_text TEXT DEFAULT '',
      reviewer_country TEXT DEFAULT '', room_type TEXT DEFAULT '', stay_month TEXT DEFAULT '', source TEXT DEFAULT 'authorized_csv',
      source_review_id TEXT DEFAULT '', fingerprint TEXT UNIQUE NOT NULL, is_demo INTEGER DEFAULT 0)""")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_review_source ON reviews(property, source, source_review_id) WHERE source_review_id <> ''")
    return con

def seed_demo():
    con = connect()
    if con.execute("SELECT COUNT(*) FROM reviews").fetchone()[0]:
        con.close(); return
    samples = [
      ("The room was spotless and the bed was comfortable", "A little street noise late at night", 8.4, "A comfortable stay", "United Kingdom", "Queen room"),
      ("Friendly receptionist and easy check-in, close to the station", "The shower pressure could be better", 8.8, "Great location", "Australia", "Double room"),
      ("Good value and a clean shared kitchen", "Room felt small for two bags", 7.6, "Good for a short visit", "New Zealand", "Studio"),
      ("Helpful staff, quiet room, and convenient transport", "Wi-Fi was slow in the evening", 8.2, "Would stay again", "Singapore", "Twin room"),
      ("Lovely area and very comfortable bed", "Bathroom had a smell on arrival", 6.5, "Nice area", "Australia", "Double room"),
      ("Easy access and friendly service", "Some noise from the hallway", 7.1, "Simple and convenient", "Ireland", "Queen room"),
      ("Clean room, excellent staff and a great location", "", 9.2, "Excellent weekend", "Canada", "King room"),
      ("Spacious room and helpful receptionist", "Price was a little expensive", 7.8, "Good overall", "United States", "Studio"),
      ("Wonderful stay, easy check-in and comfortable bed", "", 9.5, "Wonderful stay", "Australia", "Queen room"),
      ("Convenient location near cafes and transport", "Room was small and a little noisy", 6.8, "Convenient base", "France", "Double room"),
      ("Friendly staff and clean facilities", "One light was broken", 7.4, "Friendly team", "Germany", "Twin room"),
      ("Quiet, clean and great value for the area", "", 8.6, "Good value", "Australia", "Queen room"),
    ]
    today = date.today()
    for pi, prop in enumerate(PROPERTIES):
        for j, (pos, neg, rating, title, country, room) in enumerate(samples):
            dt = today - timedelta(days=(j * 3 + pi * 2) % 46)
            fp = fingerprint(prop, dt.isoformat(), rating, title, pos, neg)
            con.execute("INSERT OR IGNORE INTO reviews(property,review_date,rating,title,positive_text,negative_text,reviewer_country,room_type,source,fingerprint,is_demo) VALUES(?,?,?,?,?,?,?,?,?,?,1)", (prop,dt.isoformat(),rating,title,pos,neg,country,room,"synthetic_demo",fp))
    con.commit(); con.close()

def fingerprint(prop, dt, rating, title, pos, neg):
    return hashlib.sha256("|".join([prop,dt,str(rating),title.strip().lower(),pos.strip().lower(),neg.strip().lower()]).encode()).hexdigest()

def normalize(row):
    low = {str(k).strip().lower(): (v or "").strip() for k,v in row.items() if k is not None}
    prop = low.get("property", "")
    if prop not in PROPERTIES: raise ValueError("unknown property")
    raw_date = low.get("review_date", low.get("date", ""))
    try: dt = date.fromisoformat(raw_date[:10]).isoformat()
    except Exception: raise ValueError("invalid review_date (use YYYY-MM-DD)")
    try: rating = float(low.get("rating", ""))
    except Exception: raise ValueError("rating must be a number from 1 to 10")
    if not 1 <= rating <= 10: raise ValueError("rating must be from 1 to 10")
    combined = low.get("review_text", "")
    pos = low.get("positive_text", "") or combined
    neg = low.get("negative_text", "")
    if not (pos or neg): raise ValueError("review text is empty")
    return {"property":prop,"review_date":dt,"rating":rating,"title":low.get("title", ""),"positive_text":pos,"negative_text":neg,"reviewer_country":low.get("reviewer_country", ""),"room_type":low.get("room_type", ""),"stay_month":low.get("stay_month", ""),"source":low.get("source", "authorized_csv") or "authorized_csv","source_review_id":low.get("source_review_id", "")}

def add_rows(rows):
    con=connect(); added=0; errors=[]
    try:
      for i,row in enumerate(rows, start=2):
        try:
          r=normalize(row); fp=fingerprint(r["property"],r["review_date"],r["rating"],r["title"],r["positive_text"],r["negative_text"])
          cur=con.execute("INSERT OR IGNORE INTO reviews(property,review_date,rating,title,positive_text,negative_text,reviewer_country,room_type,stay_month,source,source_review_id,fingerprint,is_demo) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,0)",(r["property"],r["review_date"],r["rating"],r["title"],r["positive_text"],r["negative_text"],r["reviewer_country"],r["room_type"],r["stay_month"],r["source"],r["source_review_id"],fp))
          added += cur.rowcount
        except Exception as e: errors.append({"row":i,"error":str(e)})
      con.commit()
    finally: con.close()
    return {"added":added,"skipped":len(errors),"errors":errors[:20]}

def topic_list(text):
    t=text.lower()
    return [name for name, words in TOPICS.items() if any(w in t for w in words)]

def sentiment(r):
    text=(r["positive_text"]+" "+r["negative_text"]+" "+r["title"]).lower()
    score=sum(w in text for w in POS)-sum(w in text for w in NEG)
    return "positive" if score > 0 else "negative" if score < 0 else ("positive" if r["rating"]>=7 else "negative" if r["rating"]<5 else "neutral")

def get_data(q):
    prop=q.get("property",[""])[0]; start=q.get("start",[""])[0]; end=q.get("end",[""])[0]
    con=connect(); rows=[dict(r) for r in con.execute("SELECT * FROM reviews ORDER BY review_date DESC, id DESC")]; con.close()
    week_start=date.today()-timedelta(days=date.today().weekday()); prev_start=week_start-timedelta(days=7); prev_end=week_start-timedelta(days=1)
    def day(r): return date.fromisoformat(r["review_date"])
    base=[r for r in rows if not prop or r["property"]==prop]
    filtered=[r for r in base if (not start or r["review_date"]>=start) and (not end or r["review_date"]<=end)]
    current=[r for r in base if week_start<=day(r)<=date.today()]
    previous=[r for r in base if prev_start<=day(r)<=prev_end]
    def avg(rs): return round(sum(r["rating"] for r in rs)/len(rs),1) if rs else None
    for r in filtered:
      text=r["positive_text"]+" "+r["negative_text"]+" "+r["title"]
      r["topics"]=topic_list(text); r["sentiment"]=sentiment(r)
    byprop=[]
    for p in PROPERTIES:
      rs=[r for r in current if r["property"]==p]
      byprop.append({"property":p,"average":avg(rs),"count":len(rs)})
    daily=[]
    for offset in range(6,-1,-1):
      d=date.today()-timedelta(days=offset); rs=[r for r in current if day(r)==d]
      daily.append({"date":d.isoformat(),"positive":sum(sentiment(r)=="positive" for r in rs),"negative":sum(sentiment(r)=="negative" for r in rs)})
    negative=[r for r in current if sentiment(r)=="negative"]
    topic_counts={k:sum(k in topic_list(r["positive_text"]+" "+r["negative_text"]+" "+r["title"]) for r in negative) for k in TOPICS}
    return {"properties":PROPERTIES,"week_start":week_start.isoformat(),"today":date.today().isoformat(),"kpis":{"current_average":avg(current),"current_count":len(current),"previous_average":avg(previous),"previous_count":len(previous),"negative_count":len(negative)},"by_property":byprop,"daily":daily,"negative_topics":topic_counts,"reviews":filtered,"demo_count":sum(r["is_demo"] for r in filtered)}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): pass
    def respond(self, code, obj, content="application/json; charset=utf-8"):
      b=obj if isinstance(obj,bytes) else json.dumps(obj,ensure_ascii=False).encode()
      self.send_response(code); self.send_header("Content-Type",content); self.send_header("Content-Length",str(len(b))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
      u=urlparse(self.path)
      if u.path=="/api/dashboard": return self.respond(200,get_data(parse_qs(u.query)))
      if u.path=="/api/health": return self.respond(200,{"ok":True})
      path=STATIC/ ("index.html" if u.path=="/" else u.path.lstrip("/"))
      if path.is_file() and STATIC in path.parents: return self.respond(200,path.read_bytes(),"text/html; charset=utf-8" if path.suffix==".html" else "text/"+("css" if path.suffix==".css" else "javascript")+"; charset=utf-8")
      self.respond(404,{"error":"not found"})
    def do_POST(self):
      if self.path!="/api/import": return self.respond(404,{"error":"not found"})
      try:
        body=json.loads(self.rfile.read(int(self.headers.get("Content-Length",0))))
        if not isinstance(body,list): raise ValueError("Expected a JSON array of CSV rows")
        return self.respond(200,add_rows(body))
      except Exception as e: return self.respond(400,{"error":str(e)})

if __name__=="__main__":
    seed_demo()
    print("Azzurro Review Insights: http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1",8000),Handler).serve_forever()
