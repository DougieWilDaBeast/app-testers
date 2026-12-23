extends Node
## Test builds only: scripts/build/godot_android.sh adds this to its throwaway checkout, never to the game.
##
## Godot 4.8 can tell Android the name and place of every button and label, but it works the places out
## without the root viewport's canvas_transform. A game that shifts its canvas (to keep clear of a camera
## cutout, or to centre 16:9 on a wider phone) is then listed in the wrong place, and a tap on one
## button's position lands on its neighbour. This puts the shift back, on the element everything hangs from.
## Layers that don't follow the viewport (CanvasLayer.follow_viewport_enabled off) are moved too: a tap
## on one of those needs the position read off the picture.

## An element that is touched without being listed again in full loses its children, and the reader then
## aborts the game because the focused button is gone. So the root window is always queued first, writes
## itself out whole, and the correction goes on top in the same update.
var _root_queued := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS


func _process(_delta: float) -> void:
	get_tree().root.queue_accessibility_update()
	queue_accessibility_update()
	_root_queued = true


func _notification(what: int) -> void:
	if what != NOTIFICATION_ACCESSIBILITY_UPDATE or not _root_queued:
		return
	_root_queued = false
	var root := get_tree().root
	var element := root.get_accessibility_element()
	if element.is_valid():
		AccessibilityServer.update_set_transform(element, root.get_final_transform() * root.canvas_transform)
