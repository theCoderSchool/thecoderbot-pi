// PiDemo bot v2  -  rounded "TV head" robot  (parametric OpenSCAD, free: openscad.org)
//
//   HEAD  : 2" LCD (landscape) = the EYES, up top.  Camera = the NOSE, below it.
//           Two shells split 50/50 at y = 0: FACE (LCD + camera mount) and CAP (friction-fit lip).
//           The LCD is held by the 4 M2 screws + nuts that come with it: screws go in from the OUTSIDE through
//           corner holes in the bezel and the board, nuts on the inside.
//   MOUNT : no separate neck, nothing sticking out: the head bottom is FLAT and the floor is thick (hfloor) so the horn's
//           screws bite straight into it. A thin engraved line shows where the SG90 cross horn goes (a different horn:
//           just drill your own holes). Pilot holes: 3 in the cap, 1 in the face (front short arm), so the horn itself clamps the bottom of the
//           head together (no glue). The top is held loosely by one identical L hook per half
//           (the cap's is the face's turned 180 deg): push the halves together with the cap `slide` mm to the right, then slide it left.
//   BODY  : two mirror-image HALVES (split at x = 0) that click together with a tongue-and-groove seam
//           plus printed snap bumps (no glue, no screws). Raspberry Pi 4 on standoffs, port cut-outs, vents,
//           servo sunk in a neck well. Print "seam_test" first to check the snap fit.
//   PARTS TO PRINT: body_left, body_right, head_face, head_cap. Only hardware: 4 x M2 screws
//           for the camera and the 2 small screws that come with the servo.
//
// Pick what to render with `part`:
//   assembly | body_left | body_right | seam_test | head_face | head_cap
// Single parts come out in print-ready orientation.
//
// !! Dimensions are typical datasheet values. MEASURE YOUR PARTS and edit them. !!

part    = "assembly";
explode = 0;          // assembly only: pull parts apart by this many mm
show_ribbon = false;  // assembly only: show the camera ribbon path in red
cutaway = false;      // assembly only: slice the model open at x = 0 to inspect the inside
$fn     = 48;

// ---------- real parts ----------
lcd          = [58.0, 35.0, 1.6];   // Waveshare 2" module PCB, LANDSCAPE: (x, z, thickness)
lcd_glass_t  = 2.0;                  // glass stack in front of the PCB (measured ~2 mm)
lcd_glass    = [48.0, 35.0];         // measured glass: 48 x 35, as tall as the board
lcd_dx       = -1.5;                 // whole LCD board shifted so the VISIBLE picture is centred on the head
lcd_glass_dx = lcd_dx - 0.5;                 // 4.5 mm of board left of the glass, 5 mm right: spans x = -24.5 .. +23.5 (+x = toward the cable)
lcd_win      = [44.0, 34.0];         // window = measured lit area. Nothing holds the glass from the front: the board margins (left/right) stop against the shoulder behind the glass recess
lcd_win_dx   = 0.0;                  // window spans x = -20.5 .. +22.3

cam_holes    = [21, 12.5];           // OV5647 / Pi camera mounting holes
cam_pcb      = [25, 24];
cam_lens_dz  = -6.25;                // lens centre vs the hole-rectangle centre (NEGATIVE = camera mounted upside down: ribbon at the bottom). Board drawing: 4 holes 2 mm in from the edges,
                                     //   bottom pair 2 mm up, upper pair 14.5 mm up (= lens height); lens centre at x = 12.5, 14.5 up
cam_lens_d   = 8.0;                  // opening in front of the lens (the 8.5 mm barrel sits right behind it, touching the wall)
cam_boss_len = 2.5;                  // standoff length: board front face to the wall = height of the square base, so the base touches the wall
cam_base     = [8.0, 2.5];           // square base around the lens: side, height above the board (about half of the 5 mm lens+base)
cam_lens_h   = 5.0;                  // round lens (about 6 mm across): top above the board (lens + base = about 5 mm)
cam_lens_od  = 6.0;

servo_body        = [22.8, 12.4];
servo_tab_len     = 32.6;
servo_tab_t       = 2.5;
servo_tab_hole_dx = 14.25;
servo_shaft_off   = 5.6;
servo_below_deck  = 15.9;
horn_z            = 9.0;             // horn seat above the tab-seating floor
horn_len          = 36;              // 4-arm cross horn: LONG axis tip to tip
horn_short        = 20;              // ...and the SHORT axis tip to tip (the SG90 cross is not symmetric)
horn_arm_w        = 4.0;             // short arm width (constant)
horn_root_w       = 7.0;             // long arm width at the hub...
horn_tip_w        = 5.0;
horn_hole_long    = 15;              // centre of the LAST horn hole on each end of the long arm, from the hub centre (~3 mm in from the tip: MEASURE)
horn_hole_short   = 7;               // same for the short arm
horn_screw_d      = 1.6;             // pilot hole for a self-tapping 2 mm screw (the screw goes up through the horn into the head)
horn_screw_depth  = 3.0;             // pilot depth up into the floor from the flat underside (stays inside the floor, does not break through)
horn_hub_d        = 7.5;

pi_board = [85, 56, 1.4];
pi_holes = [[3.5, 3.5], [61.5, 3.5], [3.5, 52.5], [61.5, 52.5]];   // from lower-left, M2.5
pi_off = [-5, 5];                     // the Pi sits against the USB/Ethernet end (-x) and the ports edge (back, +y) so its connectors stay flush with the wall cut-outs; the spare room is at the GPIO side (front) and the SD end for wires
pi_peg_d = 2.1;                       // locating pegs through the Pi's mounting holes (2.75 mm holes): nothing to screw, the case top covers them. Slim + tapered tip so a few tenths of printer error still lets the board drop on

tol = 0.25;  lip_tol = 0.15;

// ---------- body ----------
BW = 102; BD = 80; BH = 55; BRb = 6; BRt = 14;   // was 92 x 70 x 50: +5 mm per side (and +5 up) for room around the Pi and the wires
bwall = 2.6; bfloor = 3; bdeck = 4;
well_d = 46; well_depth = 8;          // neck well sunk into the top
dz = BH - well_depth;                 // servo-tab seating floor
pi_standoff = 5;

// ---------- horn mount (flat underside) ----------
horn_clear = 0.6;                                  // play around the horn (per side) for the hub pocket and the engraved outline
horn_arm_thk = 1.8;  horn_hub_h = 3.8;              // horn: arm thickness, and total height at the hub (MEASURE)
t_neck = horn_arm_thk + 0.2;                        // the horn arms are flush with the flat head bottom (0.2 mm play): head floor sits this far above the arm bottoms
hfloor = 4.0;                                       // head floor thickness (thick so the screws bite and other horns can be drilled in)
hub_pocket = (horn_hub_h - horn_arm_thk) + 0.3;     // the taller hub gets a shallow pocket up into the floor

// ---------- head ----------
HW = 72; HF = 24.5; HB = 15; HH = 73; HR = 6;   // HF / HB = head depth in FRONT of / BEHIND the horn centre (the horn is turned square: long arm along x, short arm along y). HF is set by the ribbon slot clearing the horn's front short arm, HB by the flat floor that the horn's rear arm needs.
HD = HF + HB;  hy0 = (HB - HF)/2;     // total depth, and the y of the head's centre    // HR = head corner radius: smaller prints easier (less overhang on the rounded edges)
hwall = 2.6; hfront = 6; yc = -5.5;   // yc = split plane between face and cap: behind the front short-arm screw, in front of the hub and the long arm (3 holes on the cap, 1 on the face)
hook_w = 3.5;  hook_B = 9;  hook_ht = 3.5;       // L hook (top view): stem width, bar length (toward the other half's stem), bar thickness
hook_D = 4.5;  hook_gap = 0.5;                   // stem depth into its own half; snug fit: 0.5 mm gaps between the two hooks (was 1 mm, then 2 mm: too floppy)
hook_t = 2;  hook_dz = 1;                        // plate thickness; plate top sits this far below the ceiling (clear of the other half's ceiling)
slide = hook_B - hook_w;                         // sideways travel: push the halves together with the cap this far to the RIGHT (+x), then slide it left
hook_cut = 16;                                   // the cap's lip top strip is cut away for |x| < this so the hooks can pass
X_lip = 24;                                      // cap lip is trimmed to |x| <= X_lip so the cap can slide sideways inside the face
pocket_d = lcd[2] + 0.6;
screen_z = 47.8;  cam_z = 15.3;           // eyes (screen) up top, nose (camera) below

// ================= helpers =================
module pill(w, d, h, r) {
  hull() for (sx = [-1, 1], sy = [-1, 1], sz = [0, 1])
    translate([sx*(w/2-r), sy*(d/2-r), r + sz*(h-2*r)]) sphere(r, $fn = 64);
}
module inner_off(o) {                 // head cavity shrunk by o
  translate([0, hy0 + (hfront - hwall)/2, hfloor + o])
    pill(HW - 2*hwall - 2*o, HD - hfront - hwall - 2*o, HH - hfloor - hwall - 2*o, max(HR - hwall - o, 0.5));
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
function pi_xy(px, py) = [pi_board[0]/2 - px + pi_off[0], pi_board[1]/2 - py + pi_off[1]];   // datasheet view (px right, py up from the ports edge) turned 180 deg: ports edge at the BACK, GPIO at the front,
                                                                       // USB/Ethernet end on the LEFT (-x), SD card end on the RIGHT (+x)

// ================= BODY (two halves, split down the middle at x = 0) =================
// Print each half with its OUTER END face on the bed and the seam face up: open top, no supports.
// Halves register with a tongue (left) and groove (right) around the whole seam; glue the seam.
module body_pre() {                                  // solid body before any cut-outs
  union() {
    difference() { pill2(BW, BD, BH, BRb, BRt); inner_b(0); }
    for (h = pi_holes) translate([pi_xy(h[0], h[1])[0], pi_xy(h[0], h[1])[1], bfloor - 0.1])   // Pi standoffs
      union() { cylinder(d = 6, h = pi_standoff + 0.1); cylinder(d = pi_peg_d, h = pi_standoff + 0.1 + pi_board[2] - 0.2, $fn = 24);
                         translate([0, 0, pi_standoff + 0.1 + pi_board[2] - 0.2]) cylinder(d1 = pi_peg_d, d2 = 1.2, h = 1.0, $fn = 24); }   // post + locating peg with a tapered tip
    translate([0, 0, dz - 3]) cylinder(d = well_d + 6, h = BH - bdeck - (dz - 3) + 0.5);       // thick floor under the neck well
  }
}
module body_cuts() {
  translate([pi_xy(0, 0)[0] - 6.1, pi_off[1] - 15, bfloor + pi_standoff - 3.5]) cube([BW/2 + 1 - (pi_xy(0, 0)[0] - 6.1), 30, 8.5]);   // SD card slot (right end): centred on the board, 30 wide x 8.5 tall (card is 11 wide) so the card still clears if the Pi sits a bit off
  translate([-BW/2 - 2, pi_xy(0, 53)[1] - 2.5, bfloor + pi_standoff - 0.5]) cube([bwall + 6, 54, 18.5]);   // USB / Ethernet (left end)
  translate([pi_xy(60, 0)[0], BD/2 - bwall - 2, bfloor + pi_standoff - 1]) cube([55, bwall + 4, 9]);        // back: power, HDMI, audio + servo power lead
  for (i = [-3 : 3]) translate([i*8 - 1.5, BD/2 - bwall - 2, 19]) cube([3, bwall + 4, 7]);                 // vents
  translate([0, 0, dz]) cylinder(d = well_d, h = well_depth + 2);                                          // neck well
  translate([-servo_shaft_off - (servo_body[0] + tol)/2, -(servo_body[1] + tol)/2, dz - 4])                 // servo hole (shaft on axis)
    cube([servo_body[0] + tol, servo_body[1] + tol, 20]);
  for (sx = [-1, 1]) translate([-servo_shaft_off + sx*servo_tab_hole_dx, 0, dz - 4]) cylinder(d = 1.8, h = 5.5);
  translate([0, 0, dz - 4]) linear_extrude(20) intersection() {                                            // cable opening up to the head: from its inner edge (y = -11.3, unchanged) out to the rim of the neck well
    circle(r = well_d/2 - 1.5);                                                                             // 1.5 mm ledge left at the rim
    translate([-well_d, -well_d]) square([2*well_d, well_d - 11.3]);
  }
}
seam_t = 1.0;  seam_d = 4;  seam_gap = 0.7;  seam_dplay = 0.8;          // tongue thickness / depth / clearance (tune seam_gap if the fit is loose or tight)
bump_x = 2.6;  bump_r = 0.8;  dent_r = 0.7;             // snap bumps on the tongue, matching dimples in the groove
bump_pts = [[-26, 2.0, 0, -1], [-10, 2.0, 0, -1], [10, 2.0, 0, -1], [26, 2.0, 0, -1],     // [y, z, normal_y, normal_z] on the tongue's outer face
            [-BD/2 + bwall - seam_t, 17.3, -1, 0], [BD/2 - bwall + seam_t, 17.3, 1, 0]];
module seam_ring(o) difference() { inner_b(-o); inner_b(0); }                  // the inner skin of the wall
module body_half(side) {                                                       // side = -1 left (x<=0), +1 right (x>=0)
  difference() {
    union() {
      intersection() { body_pre(); translate([side < 0 ? -BW : 0, -BD, -1]) cube([BW, 2*BD, BH + 2]); }
      if (side < 0) {
        intersection() { seam_ring(seam_t); translate([0, -BD, -1]) cube([seam_d, 2*BD, BH + 2]); }       // tongue
        for (b = bump_pts) translate([bump_x, b[0], b[1]]) sphere(bump_r, $fn = 24);                      // snap bumps
      }
    }
    body_cuts();
    if (side > 0) {
      intersection() { seam_ring(seam_t + seam_gap); translate([-1, -BD, -1]) cube([seam_d + 1 + seam_dplay, 2*BD, BH + 2]); }   // groove (x from -1 to seam_d + seam_dplay)
      for (b = bump_pts) translate([bump_x, b[0] + b[2]*seam_gap, b[1] + b[3]*seam_gap]) sphere(dent_r, $fn = 24);   // dimples the bumps click into
    }
  }
}

// ================= HORN MOUNT =================
hub_pocket_d = 10;                     // hub pocket diameter (was horn_hub_d + 2*horn_clear = 8.7); max about 10.5 before it nears the seam at yc = -5.5
module horn_2d(c = 0) {   // SG90 cross horn outline, c = clearance per side: long arm tapers root->tip, short arm constant width
  polygon([[-horn_len/2 - c, -horn_tip_w/2 - c], [0, -horn_root_w/2 - c], [horn_len/2 + c, -horn_tip_w/2 - c],
                      [horn_len/2 + c,  horn_tip_w/2 + c], [0,  horn_root_w/2 + c], [-horn_len/2 - c,  horn_tip_w/2 + c]]);
  rotate(90) square([horn_short + 2*c, horn_arm_w + 2*c], center = true);
}
module horn_marks() {    // cut into BOTH head parts after they are built: engraved outline, hub pocket, 4 pilot holes. Nothing sticks out of the flat bottom.
  translate([0, 0, -1]) linear_extrude(1.4) difference() {          // thin engraved line (0.4 deep, 0.8 wide) around the horn
    horn_2d(horn_clear + 0.8);
    horn_2d(horn_clear);
  }
  translate([0, 0, -1]) linear_extrude(1 + hub_pocket) circle(d = hub_pocket_d);   // pocket for the taller hub (centred in the cap: the split is at y = -5.5, so r < 5.5 stays in the cap)
  for (h = [[0, horn_hole_long], [90, horn_hole_short]], sg = [-1, 1])   // pilot holes: 3 land in the cap, 1 (front short arm) in the face
    rotate(h[0]) translate([sg*h[1], 0, -0.01]) cylinder(d = horn_screw_d, h = horn_screw_depth + 0.01, $fn = 16);
}

hook_ceil  = HH - hwall;                 // inside face of the head ceiling
hook_zb    = hook_ceil - hook_dz - hook_t; // underside of the hook plates
module hook_shape() {                 // ONE hook, seam at y = 0, its own half on the -y side: stem crosses the seam, bar runs +x on the far side
  a = -(hook_B + hook_gap + hook_w)/2;
  translate([a, -hook_D, hook_zb]) cube([hook_w, hook_D + hook_gap/2 + hook_ht, hook_t]);               // stem plate
  translate([a, hook_gap/2, hook_zb]) cube([hook_B, hook_ht, hook_t]);                                   // bar, in the other half's space
  translate([a, -hook_D, hook_zb]) cube([hook_w, hook_D, hook_ceil + 0.1 - hook_zb]);                    // column up to its own ceiling
}
module hook_face() { translate([0, yc, 0]) hook_shape(); }
module hook_cap()  { translate([0, yc, 0]) rotate(180) hook_shape(); }   // the same hook turned 180 deg

// ================= HEAD =================
lcd_hole_inset = 2.5;                 // Waveshare 2" module: mounting holes 2.5 mm in from each corner (58 x 35 board)
lcd_screw_d = 2.5;                    // clearance hole in the bezel for the screen's own M2 screws (the camera standoffs use 2.0 pilots)
lcd_pcb_back = -HF + hfront - pocket_d + lcd[2];   // y of the board's back face
function lcd_hole_xz() = [for (sx = [-1, 1], sz = [-1, 1]) [lcd_dx + sx*(lcd[0]/2 - lcd_hole_inset), screen_z + sz*(lcd[1]/2 - lcd_hole_inset)]];
lcd_head_d = 4.2; lcd_cbore = 2.0;    // front recess at each screw: head pocket diameter, and how much plastic it removes (shorter screw needed)
module lcd_screw_holes() {            // clearance through the bezel (the board's holes line up behind it): screws go in from the front, heads outside, nuts behind the board
  for (h = lcd_hole_xz()) {
    translate([h[0], -HF - 1, h[1]]) rotate([-90, 0, 0]) cylinder(d = lcd_screw_d, h = lcd_pcb_back + HF + 1.01, $fn = 24);
    translate([h[0], -HF - 1, h[1]]) rotate([-90, 0, 0]) cylinder(d = lcd_head_d, h = 1 + lcd_cbore, $fn = 32);   // recess in the front so a short M2 screw reaches
  }
}
module head_face() {
  difference() {
    head_face_body();
    lcd_screw_holes();
  }
}
lcd_slot_w = 15; lcd_slot_d = 5; lcd_slot_x = 22;   // LCD wire slot in the bottom edge of the FACE: 15 mm wide (x), 5 mm deep (y, into the face), centred at x = lcd_slot_x (wire side +x, clear of the horn arm)
cam_hole_deep = 3;                    // camera pilot holes continue this far into the front wall (wall is hfront = 6 mm)
module head_face_body() {
  difference() {
    union() {
      difference() {
        intersection() { translate([0, hy0, 0]) pill(HW, HD, HH, HR); translate([-HW, -HD, -1]) cube([2*HW, HD + yc, HH + 2]); }
        inner_off(0);
      }
      hook_face();                                                    // the face's L hook
      for (sx = [-1, 1], sz = [-1, 1])                                // camera standoffs
        translate([sx*cam_holes[0]/2, -HF + hfront - 0.1, cam_z - cam_lens_dz + sz*cam_holes[1]/2])
          rotate([-90, 0, 0]) difference() {
            cylinder(d = 4.4, h = cam_boss_len + 0.1);
            translate([0, 0, 1]) cylinder(d = 2.0, h = cam_boss_len);
          }
    }
    translate([lcd_win_dx - lcd_win[0]/2, -HF - 1, screen_z - lcd_win[1]/2]) cube([lcd_win[0], hfront + 2, lcd_win[1]]);
    translate([lcd_dx - (lcd[0] + 2*tol)/2, -HF + hfront - pocket_d, screen_z - (lcd[1] + 2*tol)/2])
      cube([lcd[0] + 2*tol, pocket_d + 1, lcd[1] + 2*tol]);
    translate([lcd_glass_dx - (lcd_glass[0] + 2*tol)/2, -HF + hfront - pocket_d - lcd_glass_t - 0.2, screen_z - (lcd_glass[1] + 2*tol)/2])   // glass pocket: the glass sits in front of the board, behind the bezel
      cube([lcd_glass[0] + 2*tol, lcd_glass_t + 0.2 + 0.1, lcd_glass[1] + 2*tol]);
    translate([0, -HF - 0.01, cam_z]) rotate([-90, 0, 0]) cylinder(h = hfront + 0.02, d1 = 17.5, d2 = cam_lens_d);
    translate([0, -HF - 1, cam_z]) rotate([-90, 0, 0]) cylinder(d = cam_lens_d, h = hfront + 2);
    translate([-4.3, -HF + hfront - 1.0, cam_z - 4.3]) cube([8.6, 4, 8.6]);                   // seat 1 mm into the wall: slack in case the square base is a bit taller than 2.5 mm
    for (sx = [-1, 1], sz = [-1, 1])                                // camera screw holes: drilled on down into the wall behind the standoffs
      translate([sx*cam_holes[0]/2, -HF + hfront - 0.1 - cam_hole_deep, cam_z - cam_lens_dz + sz*cam_holes[1]/2])
        rotate([-90, 0, 0]) cylinder(d = 2.0, h = cam_hole_deep + 1 + cam_boss_len, $fn = 24);
    translate([-8.5, -HF + 10.2, -t_neck - 2]) cube([17, 3, t_neck + 14]);   // cable slot in the floor, just BEHIND the camera board and in front of the horn's front short arm: ribbon + LCD wires come up here
    translate([lcd_slot_x - lcd_slot_w/2, yc - lcd_slot_d, -1]) cube([lcd_slot_w, lcd_slot_d + 1, hfloor + 2]);   // LCD wire slot: notch in the BOTTOM edge of the face at the split line, through the floor (nothing in the cap)
    horn_marks();
  }
}

module head_cap() {
  difference() {
    union() {
      difference() {
        intersection() { translate([0, hy0, 0]) pill(HW, HD, HH, HR); translate([-HW, yc, -1]) cube([2*HW, HD, HH + 2]); }
        inner_off(0);
      }
      difference() {                                                  // friction lip (top and bottom strips only: the cap slides sideways)
        intersection() { inner_off(lip_tol); translate([-X_lip, yc - 4, -1]) cube([2*X_lip, 4.1, HH + 2]); }
        inner_off(1.6 + lip_tol);
        translate([-hook_cut, yc - 5, hook_zb - 3]) cube([2*hook_cut, 5.1, HH]);   // room for the face's hook
        translate([-HW, yc - 5, -2]) cube([2*HW, 5.1, HH + 4]);                 // no lip at all (the side tabs broke off): only the L hook holds the cap
      }
      hook_cap();                                                     // the cap's L hook (same as the face's, turned around)
    }
    horn_marks();
  }
}

// ================= fit-check ghosts =================
module ghost_servo() {    // origin = tab seating floor
  translate([-servo_shaft_off, 0, 0]) {
    translate([-servo_body[0]/2, -servo_body[1]/2, -servo_below_deck]) cube([servo_body[0], servo_body[1], servo_below_deck + 6.8]);
    translate([-servo_tab_len/2, -servo_body[1]/2, 0]) cube([servo_tab_len, servo_body[1], servo_tab_t]);
  }
  cylinder(d = 11.5, h = horn_z);
  translate([0, 0, horn_z]) linear_extrude(horn_arm_thk) horn_2d(0);
}
module ghost_lcd() {
  translate([lcd_dx - lcd[0]/2, -HF + hfront - pocket_d, screen_z - lcd[1]/2]) cube([lcd[0], lcd[2], lcd[1]]);
  translate([lcd_glass_dx - lcd_glass[0]/2, -HF + hfront - pocket_d - lcd_glass_t, screen_z - lcd_glass[1]/2])
    cube([lcd_glass[0], lcd_glass_t, lcd_glass[1]]);
}
module ghost_cam() {
  translate([-cam_pcb[0]/2, -HF + hfront + cam_boss_len, cam_z - cam_lens_dz + sign(cam_lens_dz)*3.75 - cam_pcb[1]/2]) cube([cam_pcb[0], 1.0, cam_pcb[1]]);
  translate([-cam_base[0]/2, -HF + hfront + cam_boss_len - cam_base[1], cam_z - cam_base[0]/2]) cube([cam_base[0], cam_base[1], cam_base[0]]);   // square base
  translate([0, -HF + hfront + cam_boss_len, cam_z]) rotate([90, 0, 0]) cylinder(d = cam_lens_od, h = cam_lens_h);                            // round lens
}
module ghost_ribbon() {   // camera ribbon (16 mm wide), approximate path: Pi CSI port -> front slot -> up behind the camera board
  translate([-8, -13.8, 12]) cube([16, 41, 0.4]);                                  // run along the Pi, under the servo
  translate([-8, -13.8, 12]) cube([16, 0.4, dz + horn_z + t_neck + cam_z + 4 - 12]); // up through both slots
}
module ghost_pi() {
  translate([-pi_board[0]/2 + pi_off[0], -pi_board[1]/2 + pi_off[1], bfloor + pi_standoff]) cube(pi_board);
  translate([-pi_board[0]/2 - 2 + pi_off[0], -pi_board[1]/2 + 2 + pi_off[1], bfloor + pi_standoff + pi_board[2]]) cube([19, 50, 15]);   // USB / Ethernet stack
}

// ================= assembly =================
module bot() {
  z0 = dz + horn_z;
  head_z = z0 + t_neck + explode;
  color("silver")    translate([-explode*0.4, 0, 0]) body_half(-1);
  color("gainsboro") translate([ explode*0.4, 0, 0]) body_half(1);
  translate([0, 0, head_z]) {
    color("white") { translate([0, -explode*0.4, 0]) head_face(); head_cap(); }
    %union() { ghost_lcd(); ghost_cam(); }
  }
  %translate([0, 0, dz]) ghost_servo();
  %ghost_pi();
  if (show_ribbon) color("red") ghost_ribbon();
}
module assembly() { bot(); }

// ================= dispatch (print-ready orientations) =================
if      (part == "assembly")   { if (cutaway) difference() { assembly(); translate([0, -200, -10]) cube([200, 400, 400]); } else assembly(); }
else if (part == "body_left")  translate([0, 0, BW/2]) rotate([0, -90, 0]) body_half(-1);   // outer end on the bed, seam face up
else if (part == "body_right") translate([0, 0,  BW/2]) rotate([0,  90, 0]) body_half(1);
else if (part == "seam_test")  { intersection() { body_half(-1); translate([-10, -14, -1]) cube([14.1, 28, 9]); }       // print first: does the seam click?
                                 translate([14, 0, 0]) intersection() { body_half(1); translate([-0.1, -14, -1]) cube([10.1, 28, 9]); } }
else if (part == "head_face")  translate([0, 0, HF]) rotate([90, 0, 0]) head_face();      // face on bed
else if (part == "head_cap")   translate([0, 0, HB]) rotate([-90, 0, 0]) head_cap();      // back on bed, lip up
