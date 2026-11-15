// PiDemo bobblehead bot  -  parametric OpenSCAD (free: openscad.org)
//
// Layout (front = -Y):
//   TORSO  : holds the 2" LCD (portrait, in the chest) and the SG90 servo (in the top deck).
//            Open at the back; the back COVER screws on and presses the LCD into its pocket.
//   ADAPTER: sits on the SG90 horn, has a socket for a small compression spring (the "bobble").
//   HEAD   : cyclops bot. Camera is the single eye, on the pan axis, so tracking stays centred.
//            Two shells (front + back cap, friction-fit lip). Camera ribbon exits the bottom.
//
// Pick what to render with `part`:
//   assembly | torso | cover | adapter | head_front | head_back
// Print-ready orientations are built in for the single parts.
//
// !! Dimensions below are typical datasheet values. MEASURE YOUR PARTS and edit them. !!

part    = "assembly";
explode = 0;          // assembly only: pull parts apart by this many mm
ears    = true;       // side discs on the head (need a little support when printing)
$fn     = 48;

// ---------- real parts ----------
lcd_pcb      = [35.0, 58.0, 1.6];   // Waveshare 2" ST7789 module PCB  (W, H, thickness)
lcd_glass_t  = 2.4;                  // glass + backlight stack in front of the PCB
lcd_win      = [31.6, 42.0];         // window (active area ~30.6 x 40.8 + margin)
lcd_win_dz   = 3.0;                  // window centre above PCB centre

cam_holes    = [21, 12.5];           // Pi / Arducam OV5647 mounting hole spacing (x, z)
cam_pcb      = [25, 24];
cam_lens_dz  = 1.25;                 // lens centre above hole-rectangle centre
cam_lens_d   = 10.5;                 // hole through the head front
cam_boss_len = 5;                    // standoff length (lens barrel height)

servo_body        = [22.8, 12.4];    // SG90 body footprint
servo_tab_len     = 32.6;
servo_tab_t       = 2.5;
servo_tab_hole_dx = 14.25;           // tab screw holes from body centre
servo_shaft_off   = 5.6;             // shaft is this far off body centre
servo_below_deck  = 15.9;            // body below the tab underside
horn_z            = 9.0;             // horn seat height above deck top
horn_len          = 36;              // 4-arm cross horn
horn_arm_w        = 4.6;
horn_hub_d        = 7.5;
horn_t            = 1.8;

spring_od  = 7.0;                    // craft compression spring (~6-7 mm OD)
spring_len = 24;                     // free length; ~12 mm shows between the sockets

tol = 0.25;                          // general clearance

// ---------- torso ----------
W = 64; D = 56; H = 100;
wall = 2.4; front_t = 5; deck = 4; floor_t = 3; R = 8;
screen_z = 38;                       // LCD PCB centre height
pocket_d = lcd_pcb[2] + 0.6;
boss_x   = 22; boss_len = 12; boss_d = 7;
boss_zs  = [floor_t + 3.5, H - deck - 3.5];

// ---------- adapter ----------
adapter_d = horn_len + 8;
roof = 2.2; recess = 3.8; collar_d = 13; collar_h = 7;
sock_d = spring_od + 0.4; sock_depth = 6;

// ---------- head ----------
HW = 64; HD = 52; HH = 46; HR = 8;
hwall = 2.4; hfront = 3.2; yc = 12;  // yc = split plane between front shell and back cap
cam_z = HH / 2;

// ================= helpers =================
module rr2d(w, h, r) { hull() for (sx = [-1, 1], sy = [-1, 1]) translate([sx*(w/2-r), sy*(h/2-r)]) circle(r); }
module rbox(w, d, h, r) { linear_extrude(h) rr2d(w, d, r); }       // centred XY, Z 0..h
module pill(w, d, h, r) {
  hull() for (sx = [-1, 1], sy = [-1, 1], sz = [0, 1])
    translate([sx*(w/2-r), sy*(d/2-r), r + sz*(h-2*r)]) sphere(r, $fn = 32);
}
module inner_off(o) {                 // head cavity shrunk by o
  translate([0, (hfront - hwall)/2, hwall + o])
    pill(HW - 2*hwall - 2*o, HD - hfront - hwall - 2*o, HH - 2*hwall - 2*o, max(HR - hwall - o, 0.5));
}

// ================= parts =================
module torso() {
  intersection() {
    rbox(W, D, H, R);
    difference() {
      union() {
        difference() {
          rbox(W, D, H, R);
          // cavity, open at the back
          translate([0, (front_t + 1)/2, floor_t])
            rbox(W - 2*wall, D - front_t + 1, H - deck - floor_t, R - wall);
        }
        for (sx = [-1, 1], z = boss_zs)       // cover screw bosses
          translate([sx*boss_x, D/2 - boss_len, z]) rotate([-90, 0, 0]) cylinder(d = boss_d, h = boss_len);
      }
      for (sx = [-1, 1], z = boss_zs)         // M2.5 pilot holes
        translate([sx*boss_x, D/2 - 8, z]) rotate([-90, 0, 0]) cylinder(d = 2.2, h = 9);
      // LCD window + PCB pocket
      translate([-lcd_win[0]/2, -D/2 - 1, screen_z + lcd_win_dz - lcd_win[1]/2])
        cube([lcd_win[0], front_t + 2, lcd_win[1]]);
      translate([-(lcd_pcb[0] + 2*tol)/2, -D/2 + front_t - pocket_d, screen_z - (lcd_pcb[1] + 2*tol)/2])
        cube([lcd_pcb[0] + 2*tol, pocket_d + 1, lcd_pcb[1] + 2*tol]);
      // servo hole (shaft lands on x=0,y=0) + tab screw pilots
      translate([-servo_shaft_off - (servo_body[0] + tol)/2, -(servo_body[1] + tol)/2, H - deck - 1])
        cube([servo_body[0] + tol, servo_body[1] + tol, deck + 2]);
      for (sx = [-1, 1])
        translate([-servo_shaft_off + sx*servo_tab_hole_dx, 0, H - deck - 1]) cylinder(d = 1.8, h = deck + 2);
      // camera ribbon slot through the deck
      translate([-9, 10, H - deck - 1]) cube([18, 2.6, deck + 2]);
    }
  }
}

module cover() {   // plate at y 0..wall, pads reach toward -y
  pad_len = D - front_t + (pocket_d - lcd_pcb[2]) + 0.1;
  difference() {
    translate([0, 0, H/2]) rotate([-90, 0, 0]) linear_extrude(wall) rr2d(W, H, R);
    for (sx = [-1, 1], z = boss_zs)
      translate([sx*boss_x, -1, z]) rotate([-90, 0, 0]) cylinder(d = 2.9, h = wall + 2);
    translate([-16, -1, -1]) cube([32, wall + 2, 9]);          // cable notch
  }
  for (sx = [-1, 1], sz = [-1, 1])                              // pads pressing the LCD corners
    translate([sx*(lcd_pcb[0]/2 - 4) - 3, -pad_len, screen_z + sz*(lcd_pcb[1]/2 - 5) - 3])
      cube([6, pad_len, 6]);
}

module adapter() {
  difference() {
    union() {
      cylinder(d = adapter_d, h = recess + roof);
      translate([0, 0, recess + roof - 0.01]) cylinder(d = collar_d, h = collar_h);
    }
    translate([0, 0, -1]) linear_extrude(recess + 1) {          // cross-horn recess (press/glue fit)
      circle(d = horn_hub_d + 0.6);
      square([horn_len + 0.6, horn_arm_w + 0.6], center = true);
      square([horn_arm_w + 0.6, horn_len + 0.6], center = true);
    }
    translate([0, 0, recess + roof + collar_h - sock_depth]) cylinder(d = sock_d, h = sock_depth + 1);
  }
}

module head_front() {
  difference() {
    union() {
      difference() {
        intersection() { pill(HW, HD, HH, HR); translate([-HW, -HD, -1]) cube([2*HW, HD + yc, HH + 2]); }
        inner_off(0);
      }
      translate([0, 0, hwall - 0.1]) cylinder(d = 13, h = 8);   // neck socket collar
      for (sx = [-1, 1], sz = [-1, 1])                           // camera standoffs
        translate([sx*cam_holes[0]/2, -HD/2 + hfront - 0.1, cam_z - cam_lens_dz + sz*cam_holes[1]/2])
          rotate([-90, 0, 0]) difference() { cylinder(d = 5.5, h = cam_boss_len + 0.1); translate([0,0,1]) cylinder(d = 1.7, h = cam_boss_len); }
      if (ears) for (sx = [-1, 1])
        translate([sx*(HW/2 - 1), 0, HH/2]) rotate([0, sx*90, 0]) cylinder(d = 16, h = 5);
    }
    translate([0, -HD/2 - 1, cam_z]) rotate([-90, 0, 0]) cylinder(d = cam_lens_d, h = hfront + 2);     // lens
    translate([0, -HD/2 - 1, cam_z]) rotate([-90, 0, 0]) difference() {                                  // eye ring groove
      cylinder(d = 24, h = 1.8); translate([0, 0, -1]) cylinder(d = 19, h = 4);
    }
    translate([0, 0, -1]) cylinder(d = sock_d, h = 7);                                                  // spring socket
    translate([-9, 6.5, -1]) cube([18, 2.8, hwall + 2]);                                                // ribbon slot
  }
}

module head_back() {
  difference() {
    intersection() { pill(HW, HD, HH, HR); translate([-HW, yc, -1]) cube([2*HW, HD, HH + 2]); }
    inner_off(0);
  }
  difference() {                                                  // friction-fit lip
    intersection() { inner_off(tol); translate([-HW, yc - 4, -1]) cube([2*HW, 4.1, HH + 2]); }
    inner_off(1.6 + tol);
  }
}

// ================= fit-check ghosts =================
module ghost_servo() {
  translate([-servo_shaft_off, 0, 0]) {
    translate([-servo_body[0]/2, -servo_body[1]/2, -servo_below_deck]) cube([servo_body[0], servo_body[1], servo_below_deck + 6.8]);
    translate([-servo_tab_len/2, -servo_body[1]/2, 0]) cube([servo_tab_len, servo_body[1], servo_tab_t]);
  }
  cylinder(d = 11.5, h = horn_z);
  translate([0, 0, horn_z]) linear_extrude(horn_t) { square([horn_len, horn_arm_w], center = true); square([horn_arm_w, horn_len], center = true); }
}
module ghost_lcd() {
  translate([-lcd_pcb[0]/2, -D/2 + front_t - pocket_d, screen_z - lcd_pcb[1]/2]) cube([lcd_pcb[0], lcd_pcb[2], lcd_pcb[1]]);
  translate([-lcd_win[0]/2 + 0.3, -D/2 + front_t - pocket_d - lcd_glass_t, screen_z + lcd_win_dz - lcd_win[1]/2 + 0.3])
    cube([lcd_win[0] - 0.6, lcd_glass_t, lcd_win[1] - 0.6]);
}
module ghost_cam() {
  translate([-cam_pcb[0]/2, -HD/2 + hfront + cam_boss_len, cam_z - cam_lens_dz + 3.75 - cam_pcb[1]/2]) cube([cam_pcb[0], 1.0, cam_pcb[1]]);
  translate([0, -HD/2 + hfront + cam_boss_len, cam_z]) rotate([90, 0, 0]) cylinder(d = 8.5, h = cam_boss_len);
}

// ================= assembly =================
module assembly() {
  z0 = H + horn_z;
  head_z = z0 + recess + roof + collar_h - sock_depth - 6 + spring_len + explode;
  color("silver") torso();
  color("gainsboro") translate([0, D/2 + explode, 0]) cover();
  color("orange") translate([0, 0, z0 + explode/2]) adapter();
  color("white") translate([0, 0, head_z]) { head_front(); translate([0, explode, 0]) head_back(); }
  %translate([0, 0, H]) ghost_servo();
  %ghost_lcd();
  %translate([0, 0, head_z]) ghost_cam();
  // spring
  color("dimgray") translate([0, 0, z0 + recess + roof + collar_h - sock_depth]) cylinder(d = spring_od, h = spring_len);
}

// ================= dispatch (print-ready orientations) =================
if      (part == "assembly")   assembly();
else if (part == "torso")      translate([0, 0, D/2]) rotate([90, 0, 0]) torso();           // front face on bed
else if (part == "cover")      translate([0, 0, wall]) rotate([-90, 0, 0]) cover();         // plate on bed, pads up
else if (part == "adapter")    adapter();                                                   // recess down
else if (part == "head_front") translate([0, 0, HD/2]) rotate([90, 0, 0]) head_front();     // face on bed, open side up
else if (part == "head_back")  translate([0, 0, HD/2]) rotate([-90, 0, 0]) head_back();     // back on bed, lip up
