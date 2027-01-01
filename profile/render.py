"""Build a self-contained profile graphic with Python's standard library."""
import json
from collections import Counter
from html import escape
import os
from datetime import date
from pathlib import Path
from urllib.request import Request, urlopen

QUERY = """
query($login:String!) {
  user(login:$login) {
    repositories(first:100,privacy:PUBLIC,ownerAffiliations:[OWNER],isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}) {
      totalCount
      nodes { name isArchived languages(first:50, orderBy:{field:SIZE,direction:DESC}) { edges { size node { name } } } }
    }
    contributionsCollection {
      contributionCalendar { weeks { contributionDays { date weekday contributionCount } } }
    }
  }
}"""


def fetch():
    payload = dict(query=QUERY, variables=dict(login=os.environ['GITHUB_REPOSITORY_OWNER']))
    req = Request('https://api.github.com/graphql', json.dumps(payload).encode(),
                  {'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                   'Content-Type': 'application/json'})
    with urlopen(req, timeout=30) as response:
        data = json.load(response)
    if data.get('errors'):
        raise RuntimeError(data['errors'])
    return data['data']['user']


def render(user):
    weeks = user['contributionsCollection']['contributionCalendar']['weeks'][-53:]
    days = [(x, d['weekday'], d['contributionCount'], d['date'])
            for x, week in enumerate(weeks) for d in week['contributionDays']]
    active = [d for d in days if d[2]]
    peak = max(n for x, y, n, dt in days)
    streak = best = 0
    for _, _, n, _ in days:
        streak = streak + 1 if n else 0
        best = max(best, streak)
    stats = [(sum(d[2] for d in days), 'Contributions'), (len(active), 'Active days'),
             (best, 'Best streak'), (user['repositories']['totalCount'], 'Public repos')]
    out = ['''<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="960" height="902" viewBox="0 0 960 902" font-family="Arial,sans-serif">
<title>GitHub activity and personal milestones</title>
<defs><linearGradient id="gold" x2="0" y2="1"><stop stop-color="#ffe2a0"/><stop offset="1" stop-color="#f66b22"/></linearGradient>
<radialGradient id="fire"><stop stop-color="#893210"/><stop offset="1" stop-color="#101925"/></radialGradient>
<g id="cup" fill="url(#gold)"><path d="M-14 -15H14Q14 5 3 7V13H10V17H-10V13H-3V7Q-14 5 -14 -15"/>
<path fill="none" stroke="#ffa946" stroke-width="3" d="M-13 -11H-21Q-20 1 -9 1M13 -11H21Q20 1 9 1"/>
<path fill="#81300c" d="M0 -12L2 -8L7 -7L3 -4L4 1L0 -1L-4 1L-3 -4L-7 -7L-2 -8Z"/></g></defs>
<style>text{fill:#ffefd9}.label{fill:#bdcadd;font-size:19px}.cap{fill:#ffa755;font-size:17px;font-weight:bold;letter-spacing:2px}
@media(prefers-reduced-motion:reduce){.snake{display:none}}</style>
<rect width="960" height="902" rx="18" fill="#0a111c"/>
<text fill="#ffa755" font-size="17" class="cap" x="30" y="35">GITHUB ACTIVITY</text>''']
    add = out.append
    add(f'<text x="928" y="35" text-anchor="end" fill="#bdcadd" font-size="19" class="label">{days[0][3]} — {days[-1][3]}</text>')
    for i, (value, label) in enumerate(stats):
        x = 32 + 231*i
        add(f'<text fill="#ffefd9" x="{x}" y="92" font-size="44" font-weight="bold">{value:,}</text><text fill="#bdcadd" font-size="19" class="label" x="{x}" y="120">{label}</text>')
        if i:
            add(f'<path d="M{x-25} 61v58" stroke="#283545"/>')
    month = None
    for x, y, n, dt in days:
        left, top = 31+17*x, 163+17*y
        m = date.fromisoformat(dt).strftime('%b')
        if m != month and x < 51 and (x > 0 or int(dt[-2:]) <= 10):
            add(f'<text x="{left}" y="153" font-size="15" fill="#bdcadd">{m}</text>')
            month = m
        color = '#1d2b3c' if not n else ['#9a3917','#dc571c','#ff9135','#ffce71'][min(3,int(4*(n/peak)**0.55))]
        add(f'<rect x="{left}" y="{top}" width="14" height="14" rx="3" fill="{color}"/>')
    # Make an orthogonal trail through every active square, then retrace it.
    route = [(0, 3)]
    for x, y, *_ in active + [(len(weeks)-1, 3)]:
        u, v = route[-1]
        if u != x:
            route.append((x, v))
        if v != y:
            route.append((x, y))
    if len(route) > 1:
        pts = route + route[-2::-1]
        path = 'M' + ' L'.join(f'{17*x} {17*y-51}' for x, y in pts)
        length = sum(abs(a-c)+abs(b-d) for (a,b),(c,d) in zip(pts,pts[1:]))
        duration = max(14, round(length/7))
        add('<g class="snake" transform="translate(38 221)">')
        for i in reversed(range(7)):
            color = ['#fff5d6','#ffdb80','#ffb53d','#ff8827','#ff6917','#df471c','#a33c23'][i]
            add(f'<g><animateMotion path="{path}" dur="{duration}s" begin="{-duration+i*duration/length:.4f}s" repeatCount="indefinite" rotate="auto"/><rect x="-7" y="-7" width="14" height="14" rx="5" fill="{color}"/>')
            if not i:
                add('<circle cx="3" cy="-3" r="1.6"/><circle cx="3" cy="3" r="1.6"/>')
            add('</g>')
        add('</g>')
    # The last week can be partial. Plot totals on a shared linear scale.
    recent = weeks[-12:]
    counts = [sum(day['contributionCount'] for day in w['contributionDays']) for w in recent]
    high = max(counts) or 1
    add('<text x="30" y="328" class="cap" font-size="17" fill="#ffa755">WEEKLY CONTRIBUTIONS</text>')
    add('<text x="928" y="328" text-anchor="end" font-size="17" fill="#bdcadd">Last 12 weeks</text>')
    for i, (week, total) in enumerate(zip(recent, counts)):
        x = 62 + i * 76
        h = max(1, round(total * 83 / high))
        stamp = date.fromisoformat(week['contributionDays'][0]['date']).strftime('%d %b')
        add(f'<g transform="translate({x} 453)"><title>Week of {stamp} • {total} contributions</title>')
        add('<path d="M-28 0h47l12 -7h-47Z" fill="#233348"/>')
        if total:
            add(f'<path d="M-28 0v-{h}h47V0Z" fill="#ee6520"/>')
            add(f'<path d="M19 0l12 -7v-{h}l-12 7Z" fill="#953819"/>')
            add(f'<path d="M-28 -{h}h47l12 -7h-47Z" fill="#ffcc72"/>')
            add(f'<text text-anchor="middle" y="{-h-13}" font-size="17" fill="#ffdb94">{total}</text>')
        add(f'<text text-anchor="middle" y="25" font-size="15" fill="#bdcadd">{stamp}</text></g>')
    add('<text fill="#ffa755" font-size="17" class="cap" x="30" y="531">PERSONAL TROPHIES</text>')
    for i,(n, title) in enumerate([(len(active),'Active days'),(peak,'Daily peak'),(best,'Day streak')]):
        x = 28+i*306
        tier = max(k for k in (0,1,3,5,7,10,14,21,30,50,75,100,150,200,250,300,365) if k <= n)
        label = (('First step' if tier == 1 else f'{tier}+ in a day') if i == 1 else ('First day' if tier == 1 else f'{tier}+ days')) if tier else 'In progress'
        add(f'<g transform="translate({x} 551)"><rect width="292" height="100" rx="13" fill="#101925"/><circle cx="51" cy="50" r="39" fill="url(#fire)" stroke="#864320"/><circle cx="51" cy="50" r="33" fill="none" stroke="#ffac50" stroke-width="2" stroke-dasharray="1 7"/><use xlink:href="#cup" x="51" y="50"/><text fill="#ffefd9" x="105" y="43" font-weight="bold" font-size="21">{title}</text><text x="105" y="71" fill="#bdcadd" font-size="19" class="label">{label}</text></g>')
    # Summarize only owned, public, non-fork repositories. Count bytes, not files.
    projects = [r for r in user["repositories"]["nodes"] if
                not r["isArchived"] and r["name"].lower() != 'lenagalaarachchi']
    sizes = Counter()
    for project in projects:
        for edge in project['languages']['edges']:
            sizes[edge['node']['name']] += edge['size']
    languages = sizes.most_common()
    if len(languages) > 4:
        languages = languages[:3] + [('Other', sum(amount for _, amount in languages[3:]))]
    current = 0
    for _, _, count, _ in reversed(days if days[-1][2] else days[:-1]):
        if not count:
            break
        current += 1
    add('<path d="M30 678H930" stroke="#334154"/>')
    add('<g fill="#ffad61" font-size="17" font-weight="bold" letter-spacing="2"><text x="30" y="715">LANGUAGES BY SIZE</text><text x="515" y="715">RECENT PROJECTS</text></g>')
    offset = 30
    for i, (name, amount) in enumerate(languages):
        pct = amount / sum(sizes.values())
        width = 426 * pct
        color = ['#ff872c','#8edbd6','#e8baff','#ffe5b1'][i]
        x, y = 30 + (i % 2)*220, 786 + (i//2)*30
        add(f'<rect x="{offset:.2f}" y="738" width="{width:.2f}" height="14" fill="{color}"/>')
        add(f'<text x="{x}" y="{y}" font-size="18" fill="{color}">{escape(name[:13])} {pct:.1%}</text>')
        offset += width
    for i, project in enumerate(projects[:3]):
        add(f'<text x="515" y="{752+i*32}" font-size="21" fill="#ffe9cc">{escape(project["name"][:29])}</text>')
    add(f'<text x="30" y="868" font-size="20" fill="#ffe6c7">Current streak · {current} {"day" if current == 1 else "days"}</text>')
    add('<text x="515" y="868" font-size="17" fill="#bdcadd">Public projects by latest push</text>')
    return ''.join(out) + '</svg>\n'


if __name__ == '__main__':
    Path(__file__).with_name('activity.svg').write_text(render(fetch()), encoding='utf-8')
