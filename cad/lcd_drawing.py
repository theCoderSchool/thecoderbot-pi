# Dimensioned drawing of the LCD mount in the head face plate. Run: python3 lcd_drawing.py -> lcd_mount_dims.svg
s=9.0; ox=420; oy=330; zc=47
X=lambda x: ox+x*s
Z=lambda z: oy-(z-zc)*s
o=[]
def R(x0,x1,z0,z1,**k):
    a=' '.join(f'{n.replace("_","-")}="{v}"' for n,v in k.items())
    o.append(f'<rect x="{X(x0):.1f}" y="{Z(z1):.1f}" width="{(x1-x0)*s:.1f}" height="{(z1-z0)*s:.1f}" {a}/>')
def T(x,y,t,sz=13,anchor="middle",fill="#222",extra=""):
    o.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{sz}" text-anchor="{anchor}" fill="{fill}" font-family="Helvetica,Arial" {extra}>{t}</text>')
def L(x0,y0,x1,y1,c="#c0392b",w=1,d=""):
    o.append(f'<line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="{c}" stroke-width="{w}" {d}/>')
def hdim(x0,x1,ypix,label):
    L(X(x0),ypix,X(x1),ypix); 
    for x in (x0,x1): L(X(x),ypix-5,X(x),ypix+5)
    T((X(x0)+X(x1))/2,ypix-5,label,12,fill="#c0392b")
def vdim(z0,z1,xpix,label):
    L(xpix,Z(z0),xpix,Z(z1))
    for z in (z0,z1): L(xpix-5,Z(z),xpix+5,Z(z))
    T(xpix+16,(Z(z0)+Z(z1))/2,label,12,"middle","#c0392b",extra=f'transform="rotate(-90 {xpix+16} {(Z(z0)+Z(z1))/2})"')
tol=.25
lcd_dx=-1.5
bx0,bx1=lcd_dx-29,lcd_dx+29; gx0,gx1=lcd_dx-0.5-24,lcd_dx-0.5+24
wx0,wx1=-22.0,22.0; wz0,wz1=zc-17.0,zc+17.0
o.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 800"><rect width="1000" height="800" fill="#fff"/>')
T(500,28,"LCD mount in the head face plate — front view (looking at the face from outside)",17,fill="#000",extra='font-weight="bold"')
T(500,48,"all dimensions in mm; X = 0 is the head's center line; Z measured from the head's bottom",12,fill="#555")
R(-36,36,zc-24,zc+24,fill="#f4f4f4",stroke="#999")           # head face (clipped)
R(bx0-tol,bx1+tol,zc-17.5-tol,zc+17.5+tol,fill="none",stroke="#7f8c8d",stroke_dasharray="6 4",stroke_width=1.5)
R(gx0-tol,gx1+tol,zc-17.5-tol,zc+17.5+tol,fill="none",stroke="#2980b9",stroke_dasharray="6 4",stroke_width=1.5)
R(gx0,gx0+4,zc-17.5,zc+17.5,fill="#e8d3d3",opacity=0.9)       # dead edge strip
R(wx0,wx1,wz0,wz1,fill="#fff",stroke="#000",stroke_width=2.5)  # window
o.append(f'<line x1="{X(0):.1f}" y1="{Z(zc+22):.1f}" x2="{X(0):.1f}" y2="{Z(zc-22):.1f}" stroke="#aaa" stroke-dasharray="2 4"/>')
T(X(0),Z(zc)+5,"WINDOW (you see the screen here)",13)
T(X(0),Z(zc)+22,"44 × 34",15,extra='font-weight="bold"')
T(X(gx0+2),Z(zc)-70,"dead edge",11,fill="#a05555")
# dims
hdim(wx0,wx1,Z(zc+17.5)-52,"window width 44  (X −22 … +22)")
hdim(gx0,gx1,Z(zc+17.5)-30,"glass 48  (X %.1f … %.1f)"%(gx0,gx1))
hdim(bx0,bx1,Z(zc-17.5)+34,"board 58  (X %.1f … %.1f)"%(bx0,bx1))
hdim(gx0-tol,gx1+tol,Z(zc-17.5)+58,"glass recess 48.5")
hdim(bx0-tol,bx1+tol,Z(zc-17.5)+82,"board recess 58.5")
vdim(zc-17.0,zc+17.0,X(36)+30,"window height 34")
vdim(zc-17.5,zc+17.5,X(36)+75,"glass+board height 35")
vdim(zc-17.75,zc+17.75,X(36)+120,"recess height 35.5")
# lips
T(X((gx0+wx0)/2),Z(zc-17)+0,"4.0",12,fill="#a05555")
T(X(21.9),Z(zc)-120,"no lip (glass edge)",11,"middle","#555",extra='transform="rotate(-90 %.1f %.1f)"'%(X(21.9),Z(zc)-120))
T(X(0),Z(wz1)-7,"0.5 glass edge, no lip",11,fill="#555")
# wire side
T(X(32.6),Z(zc)+4,"WIRES",12,fill="#27ae60",extra='font-weight="bold"')
T(X(32.6),Z(zc)+18,"leave here",11,fill="#27ae60")
o.append(f'<polygon points="{X(28.8):.1f},{Z(zc)-0:.1f} {X(30):.1f},{Z(zc)-5:.1f} {X(30):.1f},{Z(zc)+5:.1f}" fill="#27ae60"/>')
# legend
y=Z(zc-17.5)+120
T(60,y,"Legend:",12,"start",extra='font-weight="bold"')
L(120,y-4,150,y-4,"#000",3);T(158,y,"window opening",12,"start")
L(290,y-4,320,y-4,"#2980b9",2,'stroke-dasharray="6 4"');T(328,y,"glass recess (behind bezel)",12,"start")
L(540,y-4,570,y-4,"#7f8c8d",2,'stroke-dasharray="6 4"');T(578,y,"board recess (behind glass)",12,"start")
# ---- side section
sx0=80; sy=y+55; k=34
def Y(d): return sx0+d*k   # d = depth from front face, mm
parts=[(0,1.6,"#444","bezel 1.6"),(1.6,3.8,"#cfe3f4","glass 2.0 (+0.2 slack)"),(3.8,6.0,"#d8e8d0","board 1.6 (+0.6 slack)")]
T(60,sy-14,"Side section through the screen (front face on the left):",13,"start",extra='font-weight="bold"')
for d0,d1,c,l in parts:
    o.append(f'<rect x="{Y(d0):.1f}" y="{sy:.1f}" width="{(d1-d0)*k:.1f}" height="38" fill="{c}" stroke="#333"/>')
L(Y(0),sy+50,Y(6),sy+50);
for d in (0,1.6,3.8,6.0): L(Y(d),sy+44,Y(d),sy+56)
T(Y(.8),sy+70,"1.6",12,fill="#c0392b");T(Y(2.7),sy+70,"2.2",12,fill="#c0392b");T(Y(4.9),sy+70,"2.2",12,fill="#c0392b")
T(Y(0)-4,sy+24,"outside",12,"end")
T(Y(6)+12,sy+24,"then open space; cap pads press the board forward",12,"start")
T(Y(3),sy+92,"total front wall 6.0: bezel 1.6 + glass recess 2.2 + board recess 2.2",12)
o.append('</svg>')
open('lcd_mount_dims.svg','w').write('\n'.join(o))
