extends AudioStreamPlayer
## Test builds only: scripts/build/godot_android.sh adds this to its throwaway checkout, never to the game.
##
## Godot 4.8 can tell Android the name and place of every button and label, but it works the places out
## without the root viewport's canvas_transform. A game that shifts its canvas (to keep clear of a camera
## cutout, or to centre 16:9 on a wider phone) is then listed in the wrong place, and a tap on one
## button's position lands on its neighbour. This node tells screen.py the shift, which corrects the list.
##
## It says so in its own name, which is in the list like any other: TestersCanvas_<scale x>_<scale y>_<x>_<y>,
## scales in millionths, x and y in screen pixels. Putting the shift into Godot's list from here instead
## crashed the game (23 Dec 2026), so it only reports. It is a sound player that never plays because Android
## leaves plain nodes out of the list; sound players are in it, and draw nothing.

var _told := ""


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS


func _process(_delta: float) -> void:
	var root := get_tree().root
	var fit := root.get_final_transform()
	var shift := fit * root.canvas_transform * fit.affine_inverse()
	var says := "TestersCanvas_%d_%d_%d_%d" % [roundi(shift.x.x * 1e6), roundi(shift.y.y * 1e6),
		roundi(shift.origin.x), roundi(shift.origin.y)]
	if says != _told:
		_told = says
		name = says
		queue_accessibility_update()
