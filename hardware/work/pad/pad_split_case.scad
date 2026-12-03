// Two-piece pad tray, v2 prototype, millimetres. Origin matches pad_case.scad.
// Acrylic 246 x 179 x 5: bottom z=35, upper face z=40.
// Split x=128 keeps the two central M3 holes (x=123) whole.
// Parts print bottom down; bring them together vertically before assembly.
use <pad_case.scad>
piece = "left"; // left | right | assembly | coupon_left | coupon_right | button_coupon
W=246; D=179; base=3; tray_h=35; acrylic_t=5;
split_x=128; acrylic_clearance=0.3; rim=2;
ext=rim+acrylic_clearance; eps=0.02;
$fn=48;
joint_len=8; joint_neck=6; joint_head=12; joint_clearance=0.2;
joint_y=[30,83,145];
// Side button (power long press, screen switch short press): 12 x 12 tact switch + round cap in the
// left wall (x = 0 side), standing on the plate edge band above the plate, wired to Zero GPIO16 and GND.
// The housing sits in a pocket cut from inside; only the cap passes the outer skin.
// Switch and cap sizes are assumed (12 x 12 x 7.3 class, cap not measured): print button_coupon first.
btn_y=30;                      // case y of the switch centre (back-left, next to wiring hole W1L)
btn_z=base+10+3+6.4;           // 22.4: housing bottom 0.1 above the plate top (z 16)
btn_body=12.0; btn_clear=0.3;  // housing side and clearance per side
btn_housing=3.8;               // housing depth along the press axis (assumed)
btn_cap_d=13.0; btn_cap_clear=0.4;
assert(piece=="left" || piece=="right" || piece=="assembly" || piece=="coupon_left" || piece=="coupon_right" || piece=="button_coupon");
assert(split_x > 123+2.75+joint_clearance);
assert(btn_housing < 5 && ext+5-btn_housing >= 2);              // outer skin at least 2 mm
assert(btn_z-btn_body/2-btn_clear > base+10+3);                 // housing clear of the plate
assert(btn_y-btn_cap_d/2-btn_cap_clear > 10.5+3.5+2);           // clear of the back-left pillar (d 7)

module outer_ring() {
    difference() {
        translate([-ext,-ext,0]) cube([W+2*ext,D+2*ext,tray_h+acrylic_t]);
        // At the bottom and walls, bond the ring to the existing shell.
        translate([eps,eps,-eps]) cube([W-2*eps,D-2*eps,tray_h+acrylic_t+2*eps]);
    }
}
module full_shell() {
    difference() {
        union() { tray(); outer_ring(); }
        // Original open rear cable slots extend through the new outer wall.
        translate([14.5,-ext-eps,base]) cube([15,ext+5+2*eps,tray_h+acrylic_t-base+eps]);
        translate([184-5.5/2,-ext-eps,base]) cube([5.5,ext+5+2*eps,tray_h+acrylic_t-base+eps]);
        // The top opening clears the exact acrylic outline by 0.3 on each side.
        translate([-acrylic_clearance,-acrylic_clearance,tray_h])
            cube([W+2*acrylic_clearance,D+2*acrylic_clearance,acrylic_t+eps]);
    }
}
module button_cut() {
    // Pocket for the housing from the inner wall face, then the cap hole through the outer skin.
    translate([5-btn_housing,btn_y-btn_body/2-btn_clear,btn_z-btn_body/2-btn_clear])
        cube([btn_housing+eps,btn_body+2*btn_clear,btn_body+2*btn_clear]);
    translate([-ext-eps,btn_y,btn_z]) rotate([0,90,0])
        cylinder(d=btn_cap_d+2*btn_cap_clear,h=ext+5-btn_housing+2*eps);
}
module male2d(y) {
    polygon([[split_x-eps,y-joint_neck/2], [split_x+joint_len,y-joint_head/2],
             [split_x+joint_len,y+joint_head/2], [split_x-eps,y+joint_neck/2]]);
}
module left_part() {
    union() {
        difference() {
            intersection() { full_shell(); translate([-10,-10,-eps]) cube([split_x+10,D+20,45]); }
            button_cut();
        }
        for (y=joint_y) linear_extrude(base) male2d(y);
    }
}
module right_part() {
    difference() {
        intersection() { full_shell(); translate([split_x,-10,-eps]) cube([W-split_x+10,D+20,45]); }
        for (y=joint_y) translate([0,0,-eps]) linear_extrude(base+2*eps)
            offset(delta=joint_clearance) male2d(y);
    }
}
module coupon(left=true) {
    // Three-dimensional section of a single dovetail, with full base thickness.
    intersection() {
        if(left) left_part(); else right_part();
        translate([split_x-10,joint_y[0]-10,-eps]) cube([20,20,base+2*eps]);
    }
}
if (piece=="left") left_part();
else if(piece=="right") right_part();
else if(piece=="assembly") { left_part(); right_part(); }
else if(piece=="coupon_left") coupon(true);
else if(piece=="button_coupon") intersection() {
    // Left wall slice around the button with a strip of floor, printed as it stands.
    left_part(); translate([-ext-eps,btn_y-14,-eps]) cube([ext+10,28,tray_h+acrylic_t+2*eps]);
}
else coupon(false);
