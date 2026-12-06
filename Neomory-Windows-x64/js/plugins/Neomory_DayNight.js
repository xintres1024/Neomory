/*:
 * @target MZ
 * @plugindesc 小镇昼夜灯光。作息、对话和休息通过地图事件编辑。
 * @help 开关 20 为夜晚；地图备注 <NeomoryLights> 启用夜景和时间流逝。
 * 白天约 6 分钟，夜晚约 4 分钟。菜单和剧情对话中暂停计时。
 */

(() => {
    "use strict";

    const nightSwitch = 20;
    const phaseFrames = [6 * 60 * 60, 4 * 60 * 60];
    const updateMain = Scene_Map.prototype.updateMain;
    Scene_Map.prototype.updateMain = function() {
        updateMain.call(this);
        if (window.NeomoryFive) return; // The five-day story advances at the shop/bed.
        if (!$dataMap.meta.NeomoryLights || !this.isPlayerActive() ||
                this.isBusy() || $gameMap.isEventRunning() || $gameMessage.isBusy()) return;
        const night = $gameSwitches.value(nightSwitch);
        if ($gameSystem._neomoryClockNight !== night) {
            $gameSystem._neomoryClockNight = night;
            $gameSystem._neomoryPhaseFrames = 0;
        }
        if (++$gameSystem._neomoryPhaseFrames >= phaseFrames[Number(night)]) {
            $gameSwitches.setValue(nightSwitch, !night);
        }
    };

    // Town coordinates are recorded on the original half-size map artwork.
    const townLamps = [
        [74,80], [285,80], [74,216], [285,216], [365,202], [411,204],
        [458,202], [387,244], [440,244], [545,155], [619,155], [538,233],
        [582,238], [622,233], [769,235], [448,458], [481,441], [517,458],
        [650,460], [701,459], [742,459], [579,58], [716,58], [263,546]
    ];
    const interiorLamps = {
        2: [[3.5,5], [8.5,6], [13.5,5]], 4: [[5.5,5], [10,6], [14.5,5]],
        5: [[8.5,5], [11.5,6]], 6: [[5.5,6], [12.5,5]], 7: [[5.5,5], [12.5,5]],
        8: [[7,5], [10,5]], 9: [[5.5,6], [10,5], [14.5,6]], 10: [[5.5,6], [10,5], [14.5,6]]
    };

    function glow(radius, stops) {
        const bitmap = new Bitmap(radius * 2, radius * 2);
        const ctx = bitmap.context;
        const gradient = ctx.createRadialGradient(radius, radius, 0, radius, radius, radius);
        for (const [offset, color] of stops) gradient.addColorStop(offset, color);
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, radius * 2, radius * 2);
        bitmap.baseTexture.update();
        return bitmap;
    }

    const createLowerLayer = Spriteset_Map.prototype.createLowerLayer;
    Spriteset_Map.prototype.createLowerLayer = function() {
        createLowerLayer.call(this);
        if (!$dataMap.meta.NeomoryLights) return;
        const town = $gameMap.mapId() === 3;
        const layer = this._neomoryNight = new Sprite();
        const dusk = new ScreenSprite();
        dusk.setColor(17, 26, 63);
        dusk.opacity = town ? 157 : 93;
        layer.addChild(dusk);
        const glowBitmap = this._neomoryGlow = glow(town ? 81 : 142, [
            [0, "rgba(255,222,152,0.65)"], [0.22, "rgba(255,178,83,0.40)"],
            [0.58, "rgba(248,140,55,0.16)"], [1, "rgba(228,95,33,0)"]
        ]);
        const lamps = town ? townLamps.map(([x,y]) => [x * 2,y * 2]) :
            (interiorLamps[$gameMap.mapId()] || []).map(([x,y]) => [x * $gameMap.tileWidth(),y * $gameMap.tileHeight()]);
        this._neomoryLamps = lamps.map(([x,y]) => {
            const sprite = new Sprite(glowBitmap);
            sprite.anchor.set(0.5);
            sprite.blendMode = PIXI.BLEND_MODES.ADD;
            layer.addChild(sprite);
            return { sprite, x, y };
        });
        this._baseSprite.addChild(layer);
    };

    const update = Spriteset_Map.prototype.update;
    Spriteset_Map.prototype.update = function() {
        update.call(this);
        if (!this._neomoryNight) return;
        this._neomoryNight.visible = $gameSwitches.value(nightSwitch);
        if (!this._neomoryNight.visible) return;
        const map = this._tilemap;
        for (const { sprite, x, y } of this._neomoryLamps) {
            sprite.x = (x - map.origin.x) * map.scale.x;
            sprite.y = (y - map.origin.y) * map.scale.y;
            sprite.scale.set(map.scale.x, map.scale.y);
        }
    };

    const destroy = Spriteset_Map.prototype.destroy;
    Spriteset_Map.prototype.destroy = function(options) {
        destroy.call(this, options);
        this._neomoryGlow?.destroy();
    };
})();