// PAD print v1 accessories. mm. STL is experimental until fit checks.
// tray itself: pad_case.scad. This file produces one accessory per render.
piece = "spacers"; // spacers | usb_cover | dc_cover | led_jig | pcb_pads | tie_bases
optical_gap = 19; // measured acrylic/optical tests determine final value
wall = 5;
usb_width = 15;
dc_width = 5.5; // assumption: actual cable OD + 0.5
side_clearance = 0.2; // per side; calibrate printer
tray_height = 35;
base = 3;
cable_opening_height = 8; // from inner base; connector/cable clearance MUST be measured
cover_height = tray_height - base - cable_opening_height;
eps = 0.02;
$fn=64;
assert(piece == "spacers" || piece == "usb_cover" || piece == "dc_cover" || piece == "led_jig" || piece == "pcb_pads" || piece == "tie_bases");
assert(optical_gap > 0 && cable_opening_height > 0 && cover_height > 0);
assert(dc_width > 2*side_clearance && wall > 2*side_clearance);

module spacers() {
    for (x=[0:2], y=[0:1]) translate([x*12,y*12,0]) difference() {
        cylinder(d=7,h=optical_gap);
        translate([0,0,-eps]) cylinder(d=3.4,h=optical_gap+2*eps);
    }
}
// Flat print orientation; turn upright when fitting into the top of each rear slot.
// The block is intentionally not a fastener; secure with removable black foam tape.
module cover(width) { cube([width-2*side_clearance,cover_height,wall-2*side_clearance]); }

// Comb placed by measured markings on the foam plate, two copies, one mirrored.
// Strip row centers y=4 + n*8.333 from the end; notch opens toward +x.
module led_jig() {
    difference() {
        cube([10,133,1.2]);
        for (i=[0:15]) translate([5,4+i*1000/120-2.7,-eps]) cube([5+eps,5.4,1.2+2*eps]);
    }
}
// 11 PCB feet + 1 spare, identical 3 mm diameter and 1.5 mm nominal height.
module pcb_pads() { for (i=[0:11]) translate([(i%6)*7,floor(i/6)*7,0]) cylinder(d=3,h=1.5); }
// Adhesive-backed cable tie base: 4 x 2 mm tunnel, tie runs along y.
module tie_bases() {
    for (i=[0:1]) translate([i*20,0,0]) difference() {
        union() { cube([14,10,1]); translate([3,2,1]) cube([8,6,3]); }
        translate([5,2-eps,1]) cube([4,6+2*eps,2]);
    }
}

if (piece == "spacers") spacers();
else if (piece == "usb_cover") cover(usb_width);
else if (piece == "dc_cover") cover(dc_width);
else if (piece == "led_jig") led_jig();
else if (piece == "pcb_pads") pcb_pads();
else tie_bases();
