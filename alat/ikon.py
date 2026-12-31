import json,re,sys,zlib
# F = shape colour, B = panel colour (used for cut-outs)
st='fill="none" stroke="F" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"'
cu=st.replace('"F"','"B"').replace('"5"','"4"')
hd=lambda x,y,r,w,h:f'<circle cx="{x}" cy="{y}" r="{r}"/><path d="M{x-w} {y+r+3+h}v-{h-w*.8:.1f}a{w} {w*.8:.1f} 0 0 1 {2*w} 0v{h-w*.8:.1f}z"/>'
IK={
'undi':(['pilihan raya','PRU','PRN','PRU16','PRU-16','SPR','undi','mengundi','calon'],f'<path d="M20 6h24v24H20z"/><path d="m26 17 5 5 8-9" {cu}/><path d="M6 32h52v26H6z"/><path d="M15 32h34" {cu}/>'),
'tukul':(['waran','tangkap','mahkamah','didakwa','kes','tuduhan','rasuah','SPRM','hukuman','undang-undang','Perlembagaan'],'<g transform="rotate(-45 32 28)"><rect x="18" y="10" width="28" height="19" rx="2"/><rect x="13" y="7" width="7" height="25" rx="2"/><rect x="44" y="7" width="7" height="25" rx="2"/><rect x="29" y="29" width="6" height="34" rx="3"/></g><rect x="5" y="52" width="30" height="8" rx="2"/>'),
'syiling':(['KWSP','caruman','kewangan','wang','RM','bajet','cukai','gaji','kos sara hidup','pelabur','pelaburan','dana'],''.join(f'<rect x="{x}" y="{y}" width="24" height="8" rx="4"/>' for x,n in((6,5),(34,3)) for y in [50-10*k for k in range(n)])+'<circle cx="46" cy="16" r="9"/>'),
'graf':(['ekonomi','pertumbuhan','KDNK','pembangunan','naik','kukuh'],f'<path d="M7 42h10v16H7zM21 34h10v24H21zM35 38h10v20H35zM49 26h10v32H49z"/><path d="m8 28 15-12 13 7 19-16m-11 0h11v11" {st}/>'),
'parlimen':(['Parlimen','Dewan Rakyat','Dewan Negara','ADUN','Dewan Undangan Negeri','ahli Parlimen','DUN'],'<path d="M32 5 58 21v5H6v-5zM10 30h8v18h-8zM22 30h8v18h-8zM34 30h8v18h-8zM46 30h8v18h-8zM6 51h52v8H6z"/>'),
'masjid':(['Islam','masjid','JAKIM','mufti','zakat','syariah','ummah'],'<path d="M28 16c10 7 19 11 19 22H9c0-11 9-15 19-22zM9 41h38v18H34v-8a6 6 0 0 0-12 0v8H9z"/><path d="M51 22h7v37h-7zM54.500 9l5 10h-10z"/><path d="M30.500 3a6 6 0 1 0 2 9.500 5 5 0 0 1-2-9.500z"/>'),
'bendera':(['Jalur Gemilang','bendera','negara','Malaysia','kebangsaan','Nasional'],f'<rect x="8" y="5" width="6" height="55" rx="3"/><path d="M17 9h41v31H17z"/><path d="M38 17h20M38 25h20M17 33h41" {cu}/><circle cx="27" cy="19" r="5" fill="B"/>'),
'mahkota':(['Raja','Istana','titah','Agong','Sultan','diraja'],'<path d="M6 18l13 13L32 9l13 22 13-13-5 29H11zM11 51h42v7H11z"/>'),
'mesyuarat':(['mesyuarat','Kabinet','perhimpunan','sidang','kongres','Perhimpunan Agung'],hd(14,16,6,9,13)+hd(32,12,7,10,17)+hd(50,16,6,9,13)+'<rect x="3" y="42" width="58" height="8" rx="3"/><path d="M12 50h7v9h-7zM45 50h7v9h-7z"/>'),
'rakyat':(['rakyat','masyarakat','sivil','kumpulan','individu','belia','penduduk'],hd(14,24,7,10,24)+hd(50,24,7,10,24)+hd(32,15,9,13,33)),
'pembesar':(['gesa','desak','syor','saran','tempelak','kritikan','umum','seru','tegur','bantah'],f'<path d="M8 24h13L45 9v44L21 38H8zM13 41h10l4 17h-9z"/><path d="M51 24c4 4 4 10 0 14M56 17c8 8 8 20 0 28" {st}/>'),
'rantai':(['konsensus','sokong','sokongan','kerjasama','gabungan','bersama','perpaduan'],f'<g transform="rotate(-35 32 32)"><rect x="4" y="22" width="32" height="20" rx="10" {st.replace("5","7",1)}/><rect x="28" y="22" width="32" height="20" rx="10" {st.replace("5","7",1)}/></g>'),
'tukar':(['rombakan','rombak','tukar','ganti','perubahan','buang'],f'<path d="M10 22h40M38 9l13 13-13 13M54 44H14M26 31 13 44l13 13" {st.replace(chr(34)+"5"+chr(34),chr(34)+"7"+chr(34))}/>'),
'beg':(['menteri','jawatan','timbalan menteri','dilantik','pelantikan'],f'<path d="M22 18v-6a4 4 0 0 1 4-4h12a4 4 0 0 1 4 4v6" {st}/><rect x="5" y="18" width="54" height="39" rx="4"/><path d="M5 35h54" {cu}/><rect x="27" y="30" width="10" height="11" rx="2" fill="B"/>'),
'amaran':(['krisis','ancaman','gugat','bahaya','ketidaktentuan','kelemahan','pergolakan'],f'<path d="M32 5 61 57H3z" stroke="F" stroke-width="4" stroke-linejoin="round"/><path d="M32 23v16" {cu.replace(chr(34)+"4"+chr(34),chr(34)+"6"+chr(34))}/><circle cx="32" cy="48.500" r="3.500" fill="B"/>'),
'kalendar':(['tarikh','Januari','Februari','2027','2028','tentatif'],f'<rect x="6" y="11" width="52" height="48" rx="4"/><path d="M19 5v12M45 5v12" {st}/><path d="M6 25h52" {cu}/>'+''.join(f'<rect x="{x}" y="{y}" width="8" height="8" rx="1" fill="B"/>' for x in(14,28,42) for y in(31,44))),
'kanta':(['pantau','siasat','siasatan','semak','kaji','kajian'],f'<circle cx="27" cy="27" r="18" {st.replace(chr(34)+"5"+chr(34),chr(34)+"8"+chr(34))}/><path d="m41 41 16 16" {st.replace(chr(34)+"5"+chr(34),chr(34)+"10"+chr(34))}/>'),
'jam':(['tunggu','tangguh','penggal','lewat','baki'],f'<circle cx="32" cy="32" r="27"/><path d="M32 16v17l11 7" {cu.replace(chr(34)+"4"+chr(34),chr(34)+"6"+chr(34))}/>'),
'bas':(['pengangkutan','kereta','tren','lebuh raya','kenderaan'],'<path d="M10 8h44a5 5 0 0 1 5 5v36H5V13a5 5 0 0 1 5-5zM11 49h10v9H11zM43 49h10v9H43z"/><rect x="11" y="15" width="19" height="16" rx="2" fill="B"/><rect x="34" y="15" width="19" height="16" rx="2" fill="B"/><circle cx="15" cy="40" r="3.500" fill="B"/><circle cx="49" cy="40" r="3.500" fill="B"/>'),
'piala':(['terbaik','anugerah','juara','menang','pengiktirafan','tangga'],f'<path d="M17 6h30v17a15 15 0 0 1-30 0zM28 36h8v12h-8zM18 48h28v10H18z"/><path d="M17 12H7c0 11 4 16 11 16M47 12h10c0 11-4 16-11 16" {st}/>'),
'akhbar':([],f'<path d="M5 9h44v41a6 6 0 0 0 6 6H11a6 6 0 0 1-6-6zM52 20h7v29a3.500 3.500 0 0 1-7 0z"/><rect x="11" y="16" width="14" height="13" fill="B"/><path d="M31 18h12M31 27h12M12 36h31M12 45h31" {cu}/>'),
'mikrofon':([],f'<rect x="22" y="4" width="20" height="34" rx="10"/><path d="M13 28a19 19 0 0 0 38 0M32 47v11M20 59h24" {st}/>'),
'bual':(['politik','kepercayaan','isu','tafsiran'],f'<path d="M5 7h38v27H22L11 44V34H5z"/><path d="M48 19h11v27h-6v10L42 46H26v-7h22z"/><path d="M14 16h20M14 25h13" {cu}/>'),
}
def rx(w): return re.compile(r'(?<!\w)'+re.escape(w)+r'(?!\w)', 0 if w.isupper() or w in('Malaysia','Raja') else re.I)
RX={k:[rx(w) for w in v[0]] for k,v in IK.items()}
WEAK={'bual','bendera','mesyuarat','kalendar'}
def pilih(t,d):
    s=[]
    for k,rs in RX.items():
        a=[m.start() for r in rs if (m:=r.search(t))]; b=[1 for r in rs if r.search(d)]
        if a or b: s.append((-(min(len(a),2)*4+min(len(b),2)-(3 if k in WEAK else 0)),min(a or [999]),k))
    out=[k for *_,k in sorted(s)][:3]
    for k in sorted(('akhbar','mikrofon','bual'),key=lambda k:zlib.crc32((k+t).encode())):
        if len(out)<3 and k not in out: out.append(k)
    return out
logo=re.search(r'<g fill="#fff">.*?</g>',open('logo.svg').read(),re.S)[0]
def kad(ic):
    g=lambda k,x,F,B:f'<g transform="translate({x} 78) scale(4.3)" fill="{F}">{IK[k][1].replace(chr(34)+"F"+chr(34),chr(34)+F+chr(34)).replace(chr(34)+"B"+chr(34),chr(34)+B+chr(34))}</g>'
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630"><path d="M0 0h1200v630H0z" fill="#fff"/><path fill="#00bff2" d="M0 0h497L291 430H0z"/><path fill="#ccc" d="M909 0h291v430H703z"/>'
     +g(ic[0],62,'#000','#00bff2')+g(ic[1],462,'#000','#fff')+g(ic[2],866,'#000','#ccc')
     +'<path d="M0 430h1200v200H0z"/><svg x="60" y="462" width="502" height="136" viewBox="110 51.96 636 171.2">'+logo+'</svg><g font-family="Plus Jakarta Sans" font-weight="800" font-size="38" fill="#fff" text-anchor="end"><text x="1140" y="520">Berita Ringkas</text><text x="1140" y="568">Pelbagai Sumber</text></g></svg>')
