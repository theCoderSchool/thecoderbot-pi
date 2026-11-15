// PiDemo bot v2  -  rounded "TV head" robot  (parametric OpenSCAD, free: openscad.org)
//
//   HEAD  : 2" LCD (landscape) = the EYES, up top.  Camera = the NOSE, below it.  Engraved smile = MOUTH.
//           Two shells: FACE plate (LCD + camera mount from the back) and CAP (friction-fit lip).
//           A bulkhead in the cap presses the LCD into its pocket.
//           Headphone look: ear cups joined by a headband over the top.
//   MOUNT : no separate neck. The head cap has a "spider" foot that presses onto the SG90 cross horn
//           (add a dab of glue). No bolts, nuts or springs in the head or neck.
//   TILT  : optional printed WEDGE under the base tilts the whole bot (print it at 10 or 15 degrees).
//   BODY  : rounded base pod = TUB (Raspberry Pi 4 on standoffs, port cut-outs, vents)
//           + LID (servo sunk in a neck well). Lid screws up from the underside of the tub.
//   ANTENNA (optional): antenna = "fixed"  -> printed stalk + ball, glued in a socket (no extra parts)
//                       antenna = "spring" -> ball sits on a craft spring (the bobble!) - needs a spring
//                       antenna = "none"   -> plain head, no socket
//
// Pick what to render with `part`:
//   assembly | tub | lid | head_face | head_cap | antenna | wedge
// Single parts come out in print-ready orientation.
//
// !! Dimensions are typical datasheet values. MEASURE YOUR PARTS and edit them. !!

part    = "assembly";
antenna = "fixed";    // "fixed" | "spring" | "none"
ears    = true;       // headphones: ear cups + headband (need a little support)
wedge_deg = 0;        // assembly: show the optional tilt wedge (part = "wedge" prints it; 10 if this is 0)
explode = 0;          // assembly only: pull parts apart by this many mm
cutaway = false;      // assembly only: slice the model open at x = 0 to inspect the inside
$fn     = 48;

// ---------- real parts ----------
lcd          = [58.0, 35.0, 1.6];   // Waveshare 2" module PCB, LANDSCAPE: (x, z, thickness)
lcd_glass_t  = 2.4;                  // glass stack in front of the PCB
lcd_win      = [42.0, 31.6];         // window (active area 40.8 x 30.6 + margin)
lcd_win_dx   = 0;                    // shift window sideways if the active area is off-centre

cam_holes    = [21, 12.5];           // OV5647 / Pi camera mounting holes
cam_pcb      = [25, 24];
cam_lens_dz  = 1.25;                 // lens centre above hole-rectangle centre
cam_lens_d   = 10.5;
cam_boss_len = 5;                    // standoff length (lens barrel height)

servo_body        = [22.8, 12.4];
servo_tab_len     = 32.6;
servo_tab_t       = 2.5;
servo_tab_hole_dx = 14.25;
servo_shaft_off   = 5.6;
servo_below_deck  = 15.9;
horn_z            = 9.0;             // horn seat above the tab-seating floor
horn_len          = 36;              // 4-arm cross horn
horn_arm_w        = 4.6;
horn_hub_d        = 7.5;

pi_board = [85, 56, 1.4];
pi_holes = [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]];   // from lower-left, M2.5

spring_od = 7.0;  spring_len = 24;   // only for antenna = "spring"
tol = 0.25;  lip_tol = 0.15;

// ---------- body ----------
BW = 108; BD = 84; BH = 56; BRb = 6; BRt = 24;
bwall = 2.6; bfloor = 3; bdeck = 4;
zs = 28;                              // split height tub / lid
well_d = 50; well_depth = 8;          // neck well sunk into the top
dz = BH - well_depth;                 // servo-tab seating floor
pi_standoff = 5;
post_xy = [[-26, -36.4], [26, -36.4], [-26, 36.4], [26, 36.4]];   // lid screw posts

// ---------- horn mount (foot under the head) ----------
recess = 3.8; roof = 2.2; t_neck = recess + roof;
spider_arm_w = horn_arm_w + 5;  hub_d = 26;
band_t = 3.5; band_w = 12;            // headband thickness / width
ear_z = 46;                           // ear cup height (about eye level)
mouth_r = 16; mouth_cz = 26; mouth_span = 100; mouth_w = 3; mouth_depth = 1.2;   // engraved smile

// ---------- head ----------
HW = 90; HD = 56; HH = 88; HR = 20;
hwall = 2.6; hfront = 5; yc = -13;    // yc = split plane between face plate and cap
pocket_d = lcd[2] + 0.6;
screen_z = 56;  cam_z = 27;           // eyes (screen) up top, nose (camera) below
sock_d = spring_od + 0.4;  sock_depth = 6;  stalk_len = 24;

// ================= helpers =================
module pill(w, d, h, r) {
  hull() for (sx = [-1, 1], sy = [-1, 1], sz = [0, 1])
    translate([sx*(w/2-r), sy*(d/2-r), r + sz*(h-2*r)]) sphere(r, $fn = 64);
}
module inner_off(o) {                 // head cavity shrunk by o
  translate([0, (hfront - hwall)/2, hwall + o])
    pill(HW - 2*hwall - 2*o, HD - hfront - hwall - 2*o, HH - 2*hwall - 2*o, max(HR - hwall - o, 0.5));
}
module pill2(w, d, h, rb, rt) {       // flat-ish bottom (rb), soft dome top (rt)
  hull() for (sx = [-1, 1], sy = [-1, 1]) {
    translate([sx*(w/2-rb), sy*(d/2-rb), rb])   sphere(rb, $fn = 32);
    translate([sx*(w/2-rt), sy*(d/2-rt), h-rt]) sphere(rt, $fn = 48);
  }
}
module inner_b(o) {                   // body cavity shrunk by o
  translate([0, 0, bfloor + o])
    pill2(BW - 2*bwall - 2*o, BD - 2*bwall - 2*o, BH - bfloor - bdeck - 2*o,
          max(BRb - bwall - o, 0.5), max(BRt - bwall - o, 0.5));
}
function pi_xy(px, py) = [px - pi_board[0]/2, pi_board[1]/2 - py];   // Pi long edge along x, ports edge to the back

// ================= BODY =================
module body_tub() {
  difference() {
    union() {
      difference() {
        intersection() { pill2(BW, BD, BH, BRb, BRt); translate([-BW, -BD, -1]) cube([2*BW, 2*BD, zs + 1]); }
        inner_b(0);
      }
      for (h = pi_holes) translate([pi_xy(h[0], h[1])[0], pi_xy(h[0], h[1])[1], bfloor - 0.1])   // Pi standoffs
        difference() { cylinder(d = 6, h = pi_standoff + 0.1); translate([0, 0, 1]) cylinder(d = 2.2, h = pi_standoff); }
      for (p = post_xy) translate([p[0], p[1], bfloor - 0.1]) cylinder(d = 7, h = zs - bfloor + 0.1);   // lid screw posts
    }
    for (p = post_xy) {                                              // screws come up from underneath
      translate([p[0], p[1], -1]) cylinder(d = 2.9, h = zs + 2);
      translate([p[0], p[1], -1]) cylinder(d = 5.4, h = 2.8);
    }
    // SD card slot (left end), USB/Ethernet (right end), port slot + vents (back)
    translate([-BW/2 - 1, pi_xy(0, 22.5)[1] - 7, bfloor + pi_standoff - 1.5]) cube([bwall + 8, 14, 3.5]);
    translate([BW/2 - bwall - 4, pi_xy(0, 53)[1], bfloor + pi_standoff - 0.5]) cube([bwall + 6, 51, 16]);
    translate([pi_xy(5, 0)[0], BD/2 - bwall - 2, bfloor + pi_standoff - 1]) cube([55, bwall + 4, 9]);
    for (i = [-3 : 3]) translate([i*8 - 1.5, BD/2 - bwall - 2, 19]) cube([3, bwall + 4, 7]);
  }
}

module body_lid() {
  difference() {
    union() {
      difference() {
        intersection() { pill2(BW, BD, BH, BRb, BRt); translate([-BW, -BD, zs]) cube([2*BW, 2*BD, BH]); }
        inner_b(0);
      }
      difference() {                                                 // lip into the tub
        intersection() { inner_b(lip_tol); translate([-BW, -BD, zs - 4]) cube([2*BW, 2*BD, 4.1]); }
        inner_b(1.6 + lip_tol);
      }
      translate([0, 0, dz - 3]) cylinder(d = well_d + 6, h = BH - bdeck - (dz - 3) + 0.5);   // thick floor under the well
      for (p = post_xy) translate([p[0], p[1], zs - 0.1]) cylinder(d = 7, h = 10);          // screw bosses
    }
    for (p = post_xy) translate([p[0], p[1], zs - 1]) cylinder(d = 2.2, h = 10);
    translate([0, 0, dz]) cylinder(d = well_d, h = well_depth + 2);                          // neck well
    translate([-servo_shaft_off - (servo_body[0] + tol)/2, -(servo_body[1] + tol)/2, dz - 4])  // servo hole (shaft on axis)
      cube([servo_body[0] + tol, servo_body[1] + tol, 20]);
    for (sx = [-1, 1]) translate([-servo_shaft_off + sx*servo_tab_hole_dx, 0, dz - 4]) cylinder(d = 1.8, h = 5.5);
    translate([-9, 17, dz - 4]) cube([18, 4, 20]);                                           // cable slot
  }
}

// ================= HORN MOUNT =================
module foot() {          // spider that presses onto the SG90 cross horn; hangs under the head (z < 0)
  difference() {
    translate([0, 0, -t_neck]) union() {
      cylinder(d = hub_d, h = t_neck + 1.5);
      for (a = [45, 135]) rotate(a) hull() for (s = [-1, 1])
        translate([s*((horn_len + 6)/2 - spider_arm_w/2), 0, 0]) cylinder(d = spider_arm_w, h = t_neck + 1.5);
    }
    translate([0, 0, -t_neck - 1]) linear_extrude(recess + 1) {      // horn recess (press / glue fit)
      circle(d = horn_hub_d + 0.6);
      for (a = [45, 135]) rotate(a) square([horn_len + 0.6, horn_arm_w + 0.6], center = true);
    }
  }
}

// ================= HEAD =================
module mouth_cut() {     // engraved smile that follows the curved face
  a = mouth_span/2;
  intersection() {
    difference() {
      pill(HW, HD, HH, HR);
      translate([0, 0, mouth_depth]) pill(HW - 2*mouth_depth, HD - 2*mouth_depth, HH - 2*mouth_depth, HR - mouth_depth);
    }
    rotate([90, 0, 0]) linear_extrude(HD) translate([0, mouth_cz]) {
      intersection() {
        difference() { circle(r = mouth_r + mouth_w/2, $fn = 96); circle(r = mouth_r - mouth_w/2, $fn = 96); }
        polygon([[0, 0], [-3*mouth_r*sin(a), -3*mouth_r*cos(a)], [3*mouth_r*sin(a), -3*mouth_r*cos(a)]]);
      }
      for (k = [-1, 1]) translate([k*mouth_r*sin(a), -mouth_r*cos(a)]) circle(d = mouth_w, $fn = 24);
    }
  }
}

module head_face() {
  difference() {
    union() {
      difference() {
        intersection() { pill(HW, HD, HH, HR); translate([-HW, -HD, -1]) cube([2*HW, HD + yc, HH + 2]); }
        inner_off(0);
      }
      for (sx = [-1, 1], sz = [-1, 1])                                // camera standoffs
        translate([sx*cam_holes[0]/2, -HD/2 + hfront - 0.1, cam_z - cam_lens_dz + sz*cam_holes[1]/2])
          rotate([-90, 0, 0]) difference() {
            cylinder(d = 5.5, h = cam_boss_len + 0.1);
            translate([0, 0, 1]) cylinder(d = 1.7, h = cam_boss_len);
          }
    }
    translate([lcd_win_dx - lcd_win[0]/2, -HD/2 - 1, screen_z - lcd_win[1]/2]) cube([lcd_win[0], hfront + 2, lcd_win[1]]);
    translate([-(lcd[0] + 2*tol)/2, -HD/2 + hfront - pocket_d, screen_z - (lcd[1] + 2*tol)/2])
      cube([lcd[0] + 2*tol, pocket_d + 1, lcd[1] + 2*tol]);
    translate([0, -HD/2 - 0.01, cam_z]) rotate([-90, 0, 0]) cylinder(h = hfront + 0.02, d1 = cam_lens_d + 7, d2 = cam_lens_d);
    translate([0, -HD/2 - 1, cam_z]) rotate([-90, 0, 0]) cylinder(d = cam_lens_d, h = hfront + 2);
    mouth_cut();
  }
}

module head_cap() {
  pcb_back = -HD/2 + hfront - pocket_d + lcd[2];
  y_e = pcb_back - 0.1;                                              // pad tips press the LCD slightly
  difference() {
    union() {
      difference() {
        intersection() { pill(HW, HD, HH, HR); translate([-HW, yc, -1]) cube([2*HW, HD, HH + 2]); }
        inner_off(0);
      }
      difference() {                                                  // friction lip
        intersection() { inner_off(lip_tol); translate([-HW, yc - 4, -1]) cube([2*HW, 4.1, HH + 2]); }
        inner_off(1.6 + lip_tol);
      }
      difference() {                                                  // bulkhead + window for the cables
        intersection() { inner_off(lip_tol); translate([-HW, yc - 4, -1]) cube([2*HW, 3, HH + 2]); }
        translate([-19, yc - 5, 8]) cube([38, 5, 74]);
      }
      for (sx = [-1, 1], sz = [-1, 1])                                // LCD pressure pads
        translate([sx*(lcd[0]/2 - 4) - 3, y_e, screen_z + sz*(lcd[1]/2 - 5) - 3])
          cube([6, (yc - 4 + 0.5) - y_e, 6]);
      foot();                                                         // spider foot: presses onto the servo horn
      if (antenna != "none") translate([0, 0, HH - hwall + 0.1]) rotate([180, 0, 0]) cylinder(d = 15, h = 10);
      if (ears) {
        for (sx = [-1, 1])                                            // ear cups
          translate([sx*(HW/2 - 1), 0, ear_z]) rotate([0, sx*90, 0]) cylinder(d = 24, h = 6);
        intersection() {                                              // headband over the top, cup to cup
          difference() {
            translate([0, 0, -band_t]) pill(HW + 2*band_t, HD + 2*band_t, HH + 2*band_t, HR + band_t);
            pill(HW, HD, HH, HR);
          }
          translate([-HW, -band_w/2, ear_z]) cube([2*HW, band_w, HH]);
        }
      }
    }
    translate([-9, 17, -1]) cube([18, 4, 16]);                                                    // cable slot
    if (antenna != "none") translate([0, 0, HH + band_t + 1]) rotate([180, 0, 0]) cylinder(d = sock_d, h = sock_depth + band_t + 1);
  }
}

module antenna_part() {
  difference() {
    union() {
      intersection() { translate([0, 0, 8]) sphere(d = 16, $fn = 48); translate([-10, -10, 2]) cube([20, 20, 12]); }
      if (antenna == "fixed") translate([0, 0, 2 - stalk_len]) cylinder(d = sock_d - 0.4, h = stalk_len + 0.5);
    }
    if (antenna == "spring") translate([0, 0, 1]) cylinder(d = sock_d, h = 6);
  }
}

// ================= fit-check ghosts =================
module ghost_servo() {    // origin = tab seating floor
  translate([-servo_shaft_off, 0, 0]) {
    translate([-servo_body[0]/2, -servo_body[1]/2, -servo_below_deck]) cube([servo_body[0], servo_body[1], servo_below_deck + 6.8]);
    translate([-servo_tab_len/2, -servo_body[1]/2, 0]) cube([servo_tab_len, servo_body[1], servo_tab_t]);
  }
  cylinder(d = 11.5, h = horn_z);
  translate([0, 0, horn_z]) linear_extrude(1.8) for (a = [45, 135]) rotate(a) square([horn_len, horn_arm_w], center = true);
}
module ghost_lcd() {
  translate([-lcd[0]/2, -HD/2 + hfront - pocket_d, screen_z - lcd[1]/2]) cube([lcd[0], lcd[2], lcd[1]]);
  translate([lcd_win_dx - lcd_win[0]/2 + 0.3, -HD/2 + hfront - pocket_d - lcd_glass_t, screen_z - lcd_win[1]/2 + 0.3])
    cube([lcd_win[0] - 0.6, lcd_glass_t, lcd_win[1] - 0.6]);
}
module ghost_cam() {
  translate([-cam_pcb[0]/2, -HD/2 + hfront + cam_boss_len, cam_z - cam_lens_dz + 3.75 - cam_pcb[1]/2]) cube([cam_pcb[0], 1.0, cam_pcb[1]]);
  translate([0, -HD/2 + hfront + cam_boss_len, cam_z]) rotate([90, 0, 0]) cylinder(d = 8.5, h = cam_boss_len);
}
module ghost_pi() {
  translate([-pi_board[0]/2, -pi_board[1]/2, bfloor + pi_standoff]) cube(pi_board);
  translate([pi_board[0]/2 - 17, -pi_board[1]/2 + 2, bfloor + pi_standoff + pi_board[2]]) cube([19, 50, 15]);   // USB / Ethernet stack
}

// ================= tilt wedge (optional) =================
module rr2d(w, h, r) { hull() for (sx = [-1, 1], sy = [-1, 1]) translate([sx*(w/2-r), sy*(h/2-r)]) circle(r); }
module wedge(deg) {      // thick at the back (+y): the face tilts down. Turn it round to tilt the face up.
  ww = BW + 8; wd = BD + 8; h0 = 4; h1 = h0 + wd*tan(deg); zc = (h0 + h1)/2;
  difference() {
    intersection() {
      rotate([90, 0, 90]) linear_extrude(ww, center = true) polygon([[-wd/2, 0], [wd/2, 0], [wd/2, h1], [-wd/2, h0]]);
      linear_extrude(h1 + 1) rr2d(ww, wd, 16);
    }
    translate([0, 0, zc]) rotate([deg, 0, 0]) translate([0, 0, -2]) linear_extrude(30) rr2d(BW - 1.4, BD - 1.4, 16);   // seat for the pod
  }
}

// ================= assembly =================
module bot() {
  z0 = dz + horn_z;
  head_z = z0 + t_neck + explode;
  color("silver")    body_tub();
  color("gainsboro") translate([0, 0, explode*0.3]) body_lid();
  translate([0, 0, head_z]) {
    color("white") { translate([0, -explode*0.4, 0]) head_face(); head_cap(); }
    if (antenna == "fixed")
      color("orange") translate([0, 0, HH - sock_depth - (2 - stalk_len) + explode*0.3]) antenna_part();
    if (antenna == "spring") {
      s0 = HH - sock_depth + explode*0.3;
      color("dimgray") translate([0, 0, s0]) cylinder(d = spring_od, h = spring_len);
      color("orange")  translate([0, 0, s0 + spring_len - 7]) antenna_part();
    }
    %union() { ghost_lcd(); ghost_cam(); }
  }
  %translate([0, 0, explode*0.3 + dz]) ghost_servo();
  %ghost_pi();
}
module assembly() {
  if (wedge_deg > 0) {
    color("tan") wedge(wedge_deg);
    translate([0, 0, 4 + (BD + 8)/2*tan(wedge_deg)]) rotate([wedge_deg, 0, 0]) bot();
  } else bot();
}

// ================= dispatch (print-ready orientations) =================
if      (part == "assembly")  { if (cutaway) difference() { assembly(); translate([0, -200, -10]) cube([200, 400, 400]); } else assembly(); }
else if (part == "tub")       body_tub();                                                  // floor on bed
else if (part == "lid")       translate([0, 0, -(zs - 4)]) body_lid();                     // rim on bed (needs support under ceiling)
else if (part == "head_face") translate([0, 0, HD/2]) rotate([90, 0, 0]) head_face();      // face on bed
else if (part == "head_cap")  translate([0, 0, HD/2]) rotate([-90, 0, 0]) head_cap();      // back on bed, lip up
else if (part == "wedge")     wedge(wedge_deg > 0 ? wedge_deg : 10);                       // flat side down
else if (part == "antenna")   { if (antenna == "fixed") translate([0, 0, 14]) rotate([180, 0, 0]) antenna_part();
                                else translate([0, 0, -2]) antenna_part(); }
