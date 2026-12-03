// PAD case prototype: bottom tray; coordinates are outer back-left, x right, y front.
// Existing 234 x 167 x 3 sensor plate is now foam PVC, offset [6,6].
// openscad -o tray.stl -D 'piece="tray"' pad_case.scad
// openscad -o coupon.stl -D 'piece="coupon"' pad_case.scad
// Assembly geometry is for preview only. Measure parts before final production.
piece = "tray"; // tray | coupon | assembly
W = 246; D = 179; base = 3; wall = 5;
plate_w = 234; plate_d = 167; plate_t = 3;
lower_gap = 10; optical_gap = 19; acrylic_t = 5;
mount_d = 3.4; usb_width = 15; dc_width = 5.5; // DC cable diameter + 0.5: measure
tray_h = base + lower_gap + plate_t + optical_gap;
plate_xy = [6, 6];
mount_x = [10.5, 123, 235.5];
mount_y = [10.5, 168.5];
eps = 0.02;
$fn = 48;
assert(piece == "tray" || piece == "coupon" || piece == "assembly");
assert(plate_xy[0] >= wall && plate_xy[1] >= wall);
assert(plate_xy[0]+plate_w <= W-wall && plate_xy[1]+plate_d <= D-wall);
assert(mount_d > 3 && tray_h > base && dc_width > 0);

module tray() {
  difference() {
    cube([W, D, tray_h]);
    translate([wall, wall, base]) cube([W-2*wall,D-2*wall,tray_h-base+eps]);
    // Lower M3 fasteners reach the six 10 mm metal female-female standoffs.
    for (x = mount_x, y = mount_y)
      translate([x,y,-eps]) cylinder(d=mount_d,h=base+2*eps);
    // Two rear openings, open at the top and closed by the acrylic sheet.
    translate([14.5,-eps,base]) cube([usb_width,wall+2*eps,tray_h-base+eps]);
    translate([184-dc_width/2,-eps,base]) cube([dc_width,wall+2*eps,tray_h-base+eps]);
  }
}
module coupon() {
  // Cross section includes one bottom mounting hole and 5 mm wall.
  difference() {
    union() { cube([30,20,base]); cube([30,wall,tray_h]); }
    translate([15,10.5,-eps]) cylinder(d=mount_d,h=base+2*eps);
  }
}
module assembly() {
  color("dimgray") tray();
  color("lightgray",0.75) translate([6,6,base+lower_gap]) cube([plate_w,plate_d,plate_t]);
  color("lightblue",0.3) translate([0,0,tray_h]) cube([W,D,acrylic_t]);
  for (x = mount_x, y = mount_y) {
    color("gold") translate([x,y,base]) cylinder(d=5.5,h=lower_gap);
    color("gray") translate([x,y,base+lower_gap+plate_t]) cylinder(d=7,h=optical_gap);
  }
}
if (piece == "tray") tray();
else if (piece == "coupon") coupon();
else assembly();
