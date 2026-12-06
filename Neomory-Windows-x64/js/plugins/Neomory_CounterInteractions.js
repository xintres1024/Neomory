/*:
 * @target MZ
 * @plugindesc 记忆商店柜台道具的名称标签与点击互动
 * @help
 * 给地图事件添加 <NeomoryCounter:memory> 或 <NeomoryCounter:fate> 备注。
 * 玩家可以点击道具或标签来启动对应事件，也可以走到柜台旁按确认键。
 * 操作菜单和后续流程在各自的地图事件中编辑。
 */

(() => {
    "use strict";

    const counters = {
        memory: { title: "记忆", width: 64, height: 32, labelHeight: 45 },
        fate: { title: "命运", width: 42, height: 52, labelHeight: 65 }
    };
    const labelWidth = 52;
    const labelHeight = 25;

    class CounterLabel extends Sprite {
        constructor(event, layout) {
            const bitmap = new Bitmap(labelWidth, labelHeight);
            super(bitmap);
            this.event = event;
            this.layout = layout;
            this.anchor.set(0.5, 1);
            this.z = 6;
            bitmap.smooth = false;
            bitmap.fillRect(2, 2, 50, 22, "#251813");
            bitmap.fillRect(1, 1, 50, 21, "#7c522f");
            bitmap.fillRect(3, 3, 46, 17, "#432b21");
            bitmap.fillRect(5, 4, 42, 1, "#855e40");
            bitmap.fontFace = '"Microsoft YaHei UI", "Microsoft YaHei", sans-serif';
            bitmap.fontSize = 14;
            bitmap.textColor = "#f8deb0";
            bitmap.outlineWidth = 0;
            bitmap.drawText(layout.title, 0, 0, labelWidth, 22, "center");
            this.update();
        }

        update() {
            super.update();
            this.x = this.event.screenX();
            this.y = this.event.screenY() - this.layout.labelHeight;
            this.visible = !!this.event.page();
        }

        containsPoint(x, y) {
            if (!this.visible) {
                return false;
            }
            const offsetX = Math.abs(x - this.x);
            const fromFoot = this.event.screenY() - y;
            const onProp = offsetX <= this.layout.width / 2 + 4 &&
                fromFoot >= 4 && fromFoot <= this.layout.height + 12;
            const onLabel = offsetX <= labelWidth / 2 &&
                y >= this.y - labelHeight && y <= this.y;
            return onProp || onLabel;
        }
    }

    const createCharacters = Spriteset_Map.prototype.createCharacters;
    Spriteset_Map.prototype.createCharacters = function() {
        createCharacters.call(this);
        this._neomoryCounterLabels = [];
        for (const event of $gameMap.events()) {
            const key = event.event().meta.NeomoryCounter;
            if (Object.prototype.hasOwnProperty.call(counters, key)) {
                const label = new CounterLabel(event, counters[key]);
                this._neomoryCounterLabels.push(label);
                this._tilemap.addChild(label);
            }
        }
    };

    const processMapTouch = Scene_Map.prototype.processMapTouch;
    Scene_Map.prototype.processMapTouch = function() {
        if (TouchInput.isTriggered() && !$gameMap.isEventRunning() && !$gameMessage.isBusy()) {
            const target = this._spriteset?._neomoryCounterLabels.find(
                label => label.containsPoint(TouchInput.x, TouchInput.y)
            );
            if (target) {
                $gameTemp.clearDestination();
                this._touchCount = 0;
                target.event.start();
                return;
            }
        }
        processMapTouch.call(this);
    };
})();
