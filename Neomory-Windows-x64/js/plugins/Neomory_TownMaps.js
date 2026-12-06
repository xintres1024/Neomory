/*:
 * @target MZ
 * @plugindesc 小镇跟随镜头、店铺标牌与记忆商铺的外出入口
 *
 * @param townMapId
 * @text 小镇地图
 * @type number
 * @default 3
 *
 * @param townZoom
 * @text 小镇镜头倍率
 * @type number
 * @decimals 2
 * @min 1
 * @max 3
 * @default 1.25
 *
 * @param shopMapId
 * @text 记忆商铺室内地图
 * @type number
 * @default 2
 *
 * @param shopReturnX
 * @type number
 * @default 24
 *
 * @param shopReturnY
 * @type number
 * @default 12
 *
 * @help
 * 小镇地图使用放大的镜头并跟随玩家；其他地图保持原样。
 * 门口事件备注 <NeomoryTownSign:x,y,style> 把事件名画在城镇地图上。
 * x、y 沿用原半比例全景的像素坐标，style 可使用 shop 或 plaque。
 * 点击标牌会走向该事件。各店铺进门和返回事件可在 MZ 中编辑。
 * 记忆商铺沿用原图，在底部门槛 (8,12) 走出时返回小镇。
 */

(() => {
    "use strict";

    const parameters = PluginManager.parameters("Neomory_TownMaps");
    const townMapId = Number(parameters.townMapId || 3);
    const shopMapId = Number(parameters.shopMapId || 2);
    const shopReturnX = Number(parameters.shopReturnX || 24);
    const shopReturnY = Number(parameters.shopReturnY || 12);
    const townZoom = Number(parameters.townZoom || 1.25);
    const signCoordinateScale = 0.5;

    const isTown = map => map.mapId() === townMapId;

    const screenTileX = Game_Map.prototype.screenTileX;
    const screenTileY = Game_Map.prototype.screenTileY;
    Game_Map.prototype.screenTileX = function() {
        return screenTileX.call(this) / (isTown(this) ? townZoom : 1);
    };
    Game_Map.prototype.screenTileY = function() {
        return screenTileY.call(this) / (isTown(this) ? townZoom : 1);
    };

    const canvasToMapX = Game_Map.prototype.canvasToMapX;
    const canvasToMapY = Game_Map.prototype.canvasToMapY;
    Game_Map.prototype.canvasToMapX = function(x) {
        return canvasToMapX.call(this, x / (isTown(this) ? townZoom : 1));
    };
    Game_Map.prototype.canvasToMapY = function(y) {
        return canvasToMapY.call(this, y / (isTown(this) ? townZoom : 1));
    };

    const createDisplayObjects = Scene_Map.prototype.createDisplayObjects;
    Scene_Map.prototype.createDisplayObjects = function() {
        if (isTown($gameMap)) {
            // Recenter even when loading a save made with the old overview.
            $gamePlayer.center($gamePlayer._realX, $gamePlayer._realY);
        }
        createDisplayObjects.call(this);
    };

    const createTilemap = Spriteset_Map.prototype.createTilemap;
    Spriteset_Map.prototype.createTilemap = function() {
        createTilemap.call(this);
        if (isTown($gameMap)) {
            this._tilemap.width = Math.ceil(Graphics.width / townZoom);
            this._tilemap.height = Math.ceil(Graphics.height / townZoom);
            this._tilemap.scale.set(townZoom);
        }
    };

    class TownSign extends Sprite {
        constructor(event, details) {
            const [x, y, skin] = details.split(",");
            super(new Bitmap(skin === "shop" ? 144 : 152, 44));
            this.event = event;
            this.mapX = Number(x) / signCoordinateScale;
            this.mapY = Number(y) / signCoordinateScale;
            this.anchor.set(0.5);
            this.z = 6;
            const bitmap = this.bitmap;
            bitmap.smooth = false;
            bitmap.fontFace = '"Microsoft YaHei UI", "Microsoft YaHei", sans-serif';
            bitmap.fontSize = skin === "shop" ? 28 : 26;
            bitmap.fontBold = true;
            bitmap.outlineWidth = 0;
            if (skin === "shop") {
                bitmap.textColor = "#452417";
            } else {
                bitmap.fillRect(4, 6, bitmap.width - 8, 34, "#2b2017");
                bitmap.fillRect(6, 8, bitmap.width - 12, 29, "#8e653f");
                bitmap.fillRect(8, 10, bitmap.width - 16, 25, "#4e3627");
                bitmap.textColor = "#f9dfad";
            }
            bitmap.drawText(event.event().name, 0, 0, bitmap.width, bitmap.height - 1, "center");
            this.update();
        }

        update() {
            super.update();
            this.x = this.mapX - $gameMap.displayX() * $gameMap.tileWidth();
            this.y = this.mapY - $gameMap.displayY() * $gameMap.tileHeight();
            this.visible = Boolean(this.event.page());
        }

        contains(x, y) {
            return this.visible && Math.abs(x / townZoom - this.x) <= this.bitmap.width / 2 &&
                Math.abs(y / townZoom - this.y) <= this.bitmap.height / 2;
        }
    }

    const createCharacters = Spriteset_Map.prototype.createCharacters;
    Spriteset_Map.prototype.createCharacters = function() {
        createCharacters.call(this);
        if (isTown($gameMap)) {
            this._neomoryTownSigns = [];
            for (const event of $gameMap.events()) {
                const details = event.event().meta.NeomoryTownSign;
                if (typeof details === "string") {
                    const sign = new TownSign(event, details);
                    this._neomoryTownSigns.push(sign);
                    this._tilemap.addChild(sign);
                }
            }
        }
    };

    const processMapTouch = Scene_Map.prototype.processMapTouch;
    Scene_Map.prototype.processMapTouch = function() {
        if (isTown($gameMap) && TouchInput.isTriggered()) {
            const sign = this._spriteset?._neomoryTownSigns?.find(item =>
                item.contains(TouchInput.x, TouchInput.y));
            if (sign) {
                $gameTemp.setDestination(sign.event.x, sign.event.y);
                this._touchCount = 0;
                return;
            }
        }
        processMapTouch.call(this);
    };

    const searchLimit = Game_Player.prototype.searchLimit;
    Game_Player.prototype.searchLimit = function() {
        return isTown($gameMap) ? $gameMap.width() + $gameMap.height() : searchLimit.call(this);
    };

    const updateNonmoving = Game_Player.prototype.updateNonmoving;
    Game_Player.prototype.updateNonmoving = function(wasMoving, sceneActive) {
        updateNonmoving.call(this, wasMoving, sceneActive);
        if (wasMoving && sceneActive && $gameMap.mapId() === shopMapId && this.pos(8, 12) &&
                !this.isTransferring() && !$gameMap.isEventRunning()) {
            this.reserveTransfer(townMapId, shopReturnX, shopReturnY, 2, 0);
        }
    };
})();
