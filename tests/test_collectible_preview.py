"""Preview metadata passed through from Discord purchases."""

import msgspec

from app.lib.discord.parsing import extract_collectibles


def test_collectible_layers() -> None:
    purchases = [
        {
            "items": [
                {
                    "type": 1,
                    "sku_id": "10",
                    "id": "11",
                    "animationType": 2,
                    "effects": [
                        {"src": "intro", "duration": 900},
                        {"src": "loop", "duration": 500, "start": 900, "loop": True, "loopDelay": 80},
                    ],
                },
                {
                    "type": 3,
                    "sku_id": "12",
                    "inner_width": 300,
                    "overflow_top": 24,
                    "layers": [{"id": "rail", "type": "rail", "order": "front", "anchor": "center"}],
                },
            ]
        }
    ]
    options = extract_collectibles(purchases)
    effect = options.profile_effects[0]
    assert effect.id == "11"
    assert effect.animation_type == 2
    assert effect.animated_url == "loop"
    assert [layer.start for layer in effect.layers] == [0, 900]
    assert msgspec.to_builtins(effect.layers[1])["loopDelay"] == 80
    frame = options.profile_frames[0].frame
    assert frame is not None
    assert frame.overflow_top == 24
    assert frame.layers[0].anchor == "center"


def test_incomplete_collectibles_remain_selectable() -> None:
    items = [
        {"type": 1, "sku_id": "1", "effects": [None, {"src": "fallback"}]},
        {"type": 3, "sku_id": "2", "layers": [{"id": "future"}]},
    ]
    options = extract_collectibles([{"items": items}])
    assert options.profile_effects[0].animated_url == "fallback"
    assert options.profile_effects[0].layers == []
    assert options.profile_frames[0].frame is None
