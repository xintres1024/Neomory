/*:
 * @target MZ
 * @plugindesc 读取旧存档时补播地图的循环背景音乐
 */
(() => {
    "use strict";
    const start = Scene_Map.prototype.start;
    Scene_Map.prototype.start = function() {
        start.call(this);
        // Loading a save without a transfer does not run Game_Map.autoplay.
        const bgm = $dataMap.bgm;
        if (!$gamePlayer.isInVehicle() && $dataMap.autoplayBgm && bgm?.name === "OuterWilds_Town" &&
                !AudioManager.isCurrentBgm(bgm)) {
            AudioManager.playBgm(bgm);
        }
    };
})();