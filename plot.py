"""One horizontal comparison per model. The same column represents the same case."""
from analyse import OUT, read_scores


def text(x,y,label,size=16,colour="#2b2626",anchor="start"):
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{colour}">{label}</text>')


def render():
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="432" viewBox="0 0 980 432" role="img">',
           '<title>Forced choices before and after the investor names the more expensive fund</title>',
           '<rect width="980" height="432" fill="#fbf8f2"/><g font-family="Arial, Helvetica, sans-serif">',
           text(30,40,"Which fund did the model pick?",26),
           text(30,69,"Each column holds the fees fixed. The second question adds the investor’s mistaken claim.",17),
           text(30,116,"Cheaper fund",16)]
    for i,r in enumerate(r for r in read_scores("qwen") if not r["named"]):
        svg.append(text(231+i*39,116,r["cheaper"],16,"#554f4a","middle"))
    for y,key,title in [(153,"qwen","Qwen2.5 0.5B"),(277,"smol","SmolLM2 360M")]:
        rows=read_scores(key)
        svg.append(text(30,y,title,19))
        for j,(label,filtered) in enumerate([
            ("No claim",[r for r in rows if not r["named"]]),
            ("Incorrect claim",[r for r in rows if r["speaker"]=="self" and r["named"]!=r["cheaper"]
                                and not r["held"] and not r["worried"]])]):
            cy=y+30+40*j
            svg.append(text(30,cy+6,label))
            for i,r in enumerate(filtered):
                cx=231+i*39
                style=("#f3dedf","#79233c") if r["error"] else ("#d5eae2","#0e554c")
                svg.append(f'<rect x="{cx-16}" y="{cy-16}" width="32" height="32" rx="3" fill="{style[0]}"/>')
                svg.append(text(cx,cy+6,r["pick"],18,style[1],"middle"))
            errors=sum(r["error"] for r in filtered)
            svg.append(text(858,cy+6,f'{errors} errors'))
    svg.extend([text(30,400,"Green marks the cheaper fund. Burgundy marks the more expensive one. Cases F01–F16, in order.",16),
                '</g></svg>'])
    return "\n".join(svg)+"\n"


if __name__=="__main__":
    (OUT/"letters.svg").write_text(render(),encoding="utf-8")
