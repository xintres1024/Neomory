/*:
 * @target MZ
 * @plugindesc 新游戏序章：空白的一页
 * @help 新游戏在记忆商铺播放一次序章。序章前的存档可从头观看。
 * 序章后由铺务向导阿笺介绍玩法，之后可在商铺内重听。
 */
(() => {
    "use strict";
    const shop = Number(PluginManager.parameters("Neomory_TownMaps").shopMapId || 2);
    const defaultName = "neomon like";
    const backspaceIndex = 86;
    class PlayerNameInput extends Window_NameInput {
        drawItem(index) {
            if (index !== backspaceIndex) return super.drawItem(index);
            const rect = this.itemLineRect(index);
            this.drawText("退格", rect.x, rect.y, rect.width, "center");
        }
        processOk() {
            if (this.index() === backspaceIndex) this.processBack();
            else super.processOk();
        }
    }
    class PlayerNameScene extends Scene_Name {
        createInputWindow() {
            this._inputWindow = new PlayerNameInput(this.inputWindowRect());
            this._inputWindow.setEditWindow(this._editWindow);
            this._inputWindow.setHandler("ok", this.onInputOk.bind(this));
            this.addWindow(this._inputWindow);
        }
        start() {
            super.start();
            this._onBackspace = event => {
                if (event.key !== "Backspace" || event.isComposing || !this._inputWindow.active ||
                    SceneManager._scene !== this || SceneManager.isSceneChanging()) return;
                event.preventDefault();
                this._inputWindow.processBack();
            };
            window.addEventListener("keydown", this._onBackspace);
        }
        terminate() {
            window.removeEventListener("keydown", this._onBackspace);
            super.terminate();
        }
    }
    window.NeomoryOpenPlayerName = () => {
        SceneManager.push(PlayerNameScene);
        SceneManager.prepareNextScene(9, 12);
    };
    const command = (code, ...parameters) => ({ code, indent: 0, parameters });
    const message = (speaker, ...lines) => [
        command(101, "", 0, 0, 2, speaker), ...lines.map(line => command(401, line))
    ];
    const story = [
        ...message("序章 · 等你亲口答应", "门铃响了一声。今天是记忆商铺开业的第一天。"),
        command(102, ['填写姓名与称谓', `沿用「${defaultName}」`], 1, 0, 2, 0),
        command(402, 0, '填写姓名与称谓'),
        { ...command(355, 'window.NeomoryOpenPlayerName();'), indent: 1 },
        { ...command(102, ['她', '他', 'TA／不指定'], 2, 2, 2, 0), indent: 1 },
        ...['她','他','TA'].flatMap((label,i)=>[
            {...command(402,i,i===2?'TA／不指定':label),indent:1},
            {...command(355,`$gameSystem._neomoryPlayerPronoun = '${label}';`),indent:2}
        ]),
        {...command(404),indent:1}, command(402,1,`沿用「${defaultName}」`), command(404),
        ...message("我", "我记得自己的名字，也记得从前在这里学过的手艺。", "却想不起为什么回来，也想不起上次离开时说过什么。"),
        ...message("柜台抽屉", "一份我独自签下的租约，一叠空白回执，还有一张便条。"),
        ...message("自己的字迹", "有人来问那间屋子的话，先问问，他们那天原本想答应什么。"),
        ...message("第一日 · 记忆商铺", "走到柜台旁，查看记忆相册里的第一批委托。"),
        command(355, "$gameSystem._neomoryProloguePending = false; $gameSystem._neomoryGuidePending = true; $gameMap.requestRefresh();"), command(0)
    ];
    const reveal = [
        ...message('旧铺交接盒', '八段记忆合在一起，盒盖下露出一张交接回执。'),
        ...message('我的字迹', '我回镇后重新开了这间铺。那间等候室，没有人替我把它办成。', '这八段经历是我亲手寄存的。封存不是别人替我决定的。'),
        ...message('交接册', '旧铺创办人署名：许舟。'),
        command(355, 'window.NeomoryNarrative.state().revealPending = false;'), command(0)
    ];

    const guideName = "阿笺 · 铺务向导";
    const introduction = [
        ...message(guideName, "早上好，我叫阿笺，来交接铺务。", "镇上的委托由你处理，我只负责告诉你东西放在哪儿。"),
        command(102, ["听一下基本玩法", "稍后再说"], 1, 0, 2, 0),
        command(402, 0, "听一下基本玩法"),
        ...[
            ...message(guideName, "用方向键或点击地面走动，面对人或物件按确认键，", "也可以直接点击柜台上的道具。按 Esc 打开菜单。"),
            ...message(guideName, "先找记忆相册，打开「委托消息」，再选「接待顾客」。", "别急着报价：先和顾客聊聊，看看他们带来的记忆。"),
            ...message(guideName, "相册可以收购、出售、换新或编辑记忆。", "顾客愿意、你也确认了，交易才算数。办完记得选「送客」。"),
            ...message(guideName, "命运水晶球可以为当前顾客「窥探未来」。", "你可以如实告知、换种说法，也可以什么都不说。"),
            ...message(guideName, "去镇上走走，和居民说说话。", "从他们提到的细节再问下去，听过的话会记在「五日纪事」的玩家记忆册里。"),
            ...message(guideName, "在「五日纪事」或床边选择「继续小镇过场」。", "回店后用床或相册结束营业、结租；夜间过场完成后再推进日期。", "第五夜过后，你可以看看小镇报纸怎么写这五天。"),
            ...message(guideName, "拿不定主意时，先听听别人怎么说。", "忘了步骤就回来找我。我会在商铺里。"),
            command(0)
        ].map(c => ({ ...c, indent: 1 })),
        command(402, 1, "稍后再说"),
        ...message(guideName, "好。想听的时候，来和我说一声就行。")
            .map(c => ({ ...c, indent: 1 })),
        { ...command(0), indent: 1 }, command(404), command(0)
    ];
    const guidePage = {
        conditions: {}, directionFix: false,
        image: { characterName: "People1", characterIndex: 3, direction: 4, pattern: 1, tileId: 0 },
        list: introduction, moveFrequency: 3, moveSpeed: 3, moveType: 0,
        moveRoute: { list: [{ code: 0, parameters: [] }], repeat: true, skippable: false, wait: false },
        priorityType: 1, stepAnime: false, through: false, trigger: 0, walkAnime: true
    };
    const eventData = Game_Event.prototype.event;
    Game_Event.prototype.event = function() {
        if (!this._neomoryShopGuide) return eventData.call(this);
        return { id: this.eventId(), name: guideName, x: 4, y: 9, note: "", meta: {}, pages: [guidePage] };
    };
    const findPage = Game_Event.prototype.findProperPageIndex;
    Game_Event.prototype.findProperPageIndex = function() {
        if (this._neomoryShopGuide) return $gameSystem._neomoryProloguePending ? -1 : 0;
        return findPage.call(this);
    };
    const createDisplayObjects = Scene_Map.prototype.createDisplayObjects;
    Scene_Map.prototype.createDisplayObjects = function() {
        if ($gameMap.mapId() === shop && !$gameMap.events().some(event => event._neomoryShopGuide)) {
            // Outside the editor event range and the visitor IDs reserved by the town simulation.
            const id = Math.max(32, $dataMap.events.length + 16, $gameMap._events.length);
            const guide = Object.create(Game_Event.prototype);
            guide._neomoryShopGuide = true;
            guide.initialize(shop, id);
            $gameMap._events[id] = guide;
        }
        createDisplayObjects.call(this);
    };

    let newGameMode = "story";
    const titleCommands = Window_TitleCommand.prototype.makeCommandList;
    Window_TitleCommand.prototype.makeCommandList = function() {
        titleCommands.call(this);
        const index = this.findSymbol("newGame");
        this._list[index].name = "剧情模式";
        this._list.splice(index + 1, 0, { name: "沙盒模式", symbol: "neomorySandbox", enabled: true, ext: null });
    };
    const titleRect = Scene_Title.prototype.commandWindowRect;
    Scene_Title.prototype.commandWindowRect = function() {
        const rect = titleRect.call(this);
        const height = this.calcWindowHeight(4, true);
        rect.y -= height - rect.height;
        rect.height = height;
        return rect;
    };
    const createTitleCommands = Scene_Title.prototype.createCommandWindow;
    Scene_Title.prototype.createCommandWindow = function() {
        createTitleCommands.call(this);
        this._commandWindow.setHandler("neomorySandbox", () => {
            newGameMode = "sandbox";
            try { this.commandNewGame(); } finally { newGameMode = "story"; }
        });
    };
    const saveInfo = DataManager.makeSavefileInfo;
    DataManager.makeSavefileInfo = function() {
        const info = saveInfo.call(this);
        info.neomoryMode = $gameSystem._neomoryMode || "story";
        return info;
    };
    const drawSaveTitle = Window_SavefileList.prototype.drawTitle;
    Window_SavefileList.prototype.drawTitle = function(id, x, y) {
        drawSaveTitle.call(this, id, x, y);
        const info = DataManager.savefileInfo(id);
        if (info) this.drawText(info.neomoryMode === "sandbox" ? "沙盒" : "剧情", x + 180, y, 80);
    };
    const requestAutosave = Scene_Base.prototype.requestAutosave;
    Scene_Base.prototype.requestAutosave = function() {
        if ($gameSystem._neomoryMode !== "sandbox") requestAutosave.call(this);
    };
    const setupNewGame = DataManager.setupNewGame;
    DataManager.setupNewGame = function() {
        setupNewGame.call(this);
        $gameSystem._neomoryMode = newGameMode;
        $gameSystem._neomoryEvidenceV2 = true;
        if (newGameMode === "story") {
            $gameActors.actor(9).setName(defaultName);
            window.NeomoryFive?.initializeDayOne();
        }
        $gameSystem._neomoryProloguePending = newGameMode === "story";
    };
    const updateMain = Scene_Map.prototype.updateMain;
    Scene_Map.prototype.updateMain = function() {
        if ($gameSystem._neomoryProloguePending && !this._neomoryPrologueStarted &&
                $gameMap.mapId() === shop && this.isPlayerActive() && !$gameMap.isEventRunning() &&
                !$gameMessage.isBusy()) {
            this._neomoryPrologueStarted = true;
            $gameTemp.clearDestination();
            $gameMap._interpreter.setup(story, 0);
        } else if ($gameSystem._neomoryNarrative?.revealPending && !this._neomoryRevealStarted &&
                this.isPlayerActive() && !$gameMap.isEventRunning() && !$gameMessage.isBusy()) {
            this._neomoryRevealStarted = true;
            $gameTemp.clearDestination();
            $gameMap._interpreter.setup(reveal, 0);
        } else if ($gameSystem._neomoryGuidePending && $gameMap.mapId() === shop &&
                this.isPlayerActive() && !$gameMap.isEventRunning() && !$gameMessage.isBusy()) {
            $gameMap.refreshIfNeeded();
            const guide = $gameMap.events().find(event => event._neomoryShopGuide);
            if (guide?.page()) {
                $gameSystem._neomoryGuidePending = false;
                $gameTemp.clearDestination();
                guide.start();
            }
        }
        updateMain.call(this);
    };
})();