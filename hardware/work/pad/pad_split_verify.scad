// Empty geometry is success: nominal collision probes for pad_split_case.scad.
use <pad_split_case.scad>
probe="joint"; lift=0;
$fn=48;
if (probe=="joint") intersection() { left_part(); right_part(); }
else if(probe=="lift") intersection() { left_part(); translate([0,0,lift]) right_part(); }
else if(probe=="acrylic") intersection() {
    union(){ left_part(); right_part(); }
    translate([0,0,35]) cube([246,179,5]);
}
else if(probe=="screws") intersection() {
    union(){ left_part(); right_part(); }
    for (x=[10.5,123,235.5], y=[10.5,168.5]) translate([x,y,-0.01]) cylinder(d=3.3,h=3.02,$fn=48);
}
