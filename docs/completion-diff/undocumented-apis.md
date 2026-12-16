# 文档未覆盖的接口与事件

> **来源与口径**
>
> - 比对对象：社区补全库 `mc-netease-sdk-nyrev` 3.10.0.81447 与 `modsdk_mcp_server/docs/`、`modsdk_mcp_server/input/` 下的 Markdown。
> - 生成脚本：[inventory.py](inventory.py)。
> - 本文只列出**符号名与计数**，用于定位文档缺口；不附带 SDK 源码实现，也不构成接口表的再分发。
> - `modsdk_mcp_server/` 不随本仓库分发；两个补全库随仓库保留在 `.venv/` 与 `.venv27/` 的 `Lib/site-packages/` 下。

---

# 文档未覆盖的接口与事件

比对对象：`mc-netease-sdk-nyrev` 3.10.0.81447（`.venv/Lib/site-packages`）。

文档范围：`modsdk_mcp_server/docs/` 与 `modsdk_mcp_server/input/` 下的 Markdown；接口清单以 `modsdk_mcp_server/docs/interface.json` 的 1702 个 API 为准，事件索引以 `modsdk_mcp_server/docs/events.json` 的 304 条（去重 302 个名字）为准。

## 摘要

- 补全库共有 2405 个公开函数/方法，其中 1702 个能对应到 API 索引；**641 个公开可调用项、504 个不同名字**没有进入 API 索引（不含 62 个 dunder）。
- 在这 641 个里，**200 个可调用项（163 个名字）在 docs/input Markdown 中完全没有出现**，是最明确的一批“文档没写”的接口。其余 441 个名字在文档某处出现过，但没有自己的 API 索引条目，需要把示例/同名 API 和真正的接口文档分开看。
- 未进入 API 索引的类有 130 个；其中 7 个公开类名在 docs/input 的 Markdown 与 JSON 中都没有出现：`BlockEntityData`、`MainPool`、`MasterSystem`、`NativeScreenRegisterData`、`PistonFacing`、`ServerEvent`、`ServiceSystem`。
- 补全库里有 **26 个内部服务端事件常量**（`lobbyGame`、`master`、`service` 的 `serverEvent.py`）；其中 25 个在官方文档里完全没有出现，`StoreBuySuccServerEvent` 是文档中已有的。
- 官方文档的 302 个事件在补全库中没有以事件符号形式出现；QuModLibs 的 `EventRegistry` 覆盖了 296 个，缺少 6 个文档事件。

> 判定口径：本文的“没写”分成两层。第一层是不在 API 索引，第二层是名字在 docs/input Markdown 中也完全不存在。`nameMentionedButUnindexed` 只代表名字出现过，很多是示例里的工厂方法或与其他类同名的接口，不能自动当作已文档化。

## 一、文档完全未提及的接口（200 个可调用项 / 163 个名字）

### lobbyGame/netgameApi.py（50）
- `AddGetPlayerLockTask`
- `ChangeAllPerformanceSwitch`
- `ChangePerformanceSwitch`
- `CheckMasterExist`
- `DelForbidDragonEggTeleportField`
- `DelForbidFlowField`
- `EnableNetgamePacketIdStatistics`
- `GetAndClearNetgamePacketIdStatistics`
- `GetCommonConfig`
- `GetConnectingProxyIdOfPlayer`
- `GetLastFrameTime`
- `GetMongoConfig`
- `GetMysqlConfig`
- `GetOnlinePlayerNum`
- `GetPlatformUid`
- `GetPlayerIdByUid`
- `GetPlayerIpHash`
- `GetPlayerLockResult`
- `GetPlayerNickname`
- `GetRedisConfig`
- `GetServerId`
- `GetServerProtocolVersion`
- `GetUidIsSilent`
- `HidePlayerFootprint`
- `HidePlayerMagicCircle`
- `IsPlayerPeUser`
- `IsServiceConnected`
- `IsShowDebugLog`
- `NotifyClientToOpenShopUi`
- `RegisterOpCommand`
- `ReleasePlayerLockResult`
- `ResetServer`
- `ResponseOpCommandFail`
- `ResponseOpCommandSuccess`
- `SetAutoRespawn`
- `SetCityMode`
- `SetEnableLimitArea`
- `SetForbidDragonEggTeleportField`
- `SetForbidFlowField`
- `SetGracefulShutdownOk`
- `SetLevelGameType`
- `SetShowFakeSeed`
- `SetShutdownOk`
- `ShieldPlayerJoinText`
- `ShutdownServer`
- `StartChunkProfile`
- `StopChunkProfile`
- `StopShowFakeSeed`
- `TryToKickoutPlayer`
- `UnRegisterOpCommand`

### apolloCommon/commonNetgameApi.py（24）
- `ChangeDatabaseSlowLogLimit`
- `CloseAsyncTaskSlowCheck`
- `ConvertBsonToInt`
- `DumpAsyncTaskPool`
- `GetApolloGameId`
- `GetApolloGameKey`
- `GetApolloReviewStage`
- `GetApolloUniqueId`
- `GetModJsonConfig`
- `GetModJsonConfigByName`
- `GetModScriptRootDir`
- `GetOnlineKey`
- `GetOnlineServerInfoOfMultiPlayers`
- `GetOnlineServerInfoOfPlayer`
- `GetServerType`
- `GetWeekOnlineKey`
- `OpenAsyncTaskSlowCheck`
- `StartDatabaseProfile`
- `StartYappiProfile`
- `StopDatabaseMysqlProfile`
- `StopYappiProfile`
- `ToPcUid`
- `ToPeUid`
- `UnicodeConvert`

### master/netgameApi.py（16）
- `BanUser`
- `GetBanUserInfo`
- `GetCommonConfig`
- `GetGameTypeByServerId`
- `GetOnlineUidList`
- `GetProtocolVersionByUID`
- `GetServerIdByUid`
- `GetServerIdsByGameType`
- `GetServerLoadedModsById`
- `GetServerLoadedModsByType`
- `GetUserSilentInfo`
- `IsService`
- `SetLoginStratege`
- `SilentByUID`
- `UnBanUser`
- `UnSilentByUID`

### master/serverManager.py（15）
- `GetAllResetingServers`
- `GetAllServerStatus`
- `GetAllServersOnlineNum`
- `GetConnectedLobbyAndGameIds`
- `GetOneServerStatus`
- `GetOnlineNumByServerId`
- `GetOnlineNumByServerType`
- `GetServerProtocolVersion`
- `GetTotalOnlineNum`
- `IsConnectedServer`
- `IsValidServer`
- `ResetServer`
- `RollingCloseServers`
- `RollingUpdateServers`
- `StopServerByServerid`

### apolloCommon/launcherApi.py（10）
- `ApplyUserFriend`
- `GetPcGameUserLike`
- `GetPeGameUserStars`
- `GetUIDByNickname`
- `GetUserAuthInfo`
- `GetUserFriend`
- `GetUserGuest`
- `GetUsersVIP`
- `IsGameUnderMaintenance`
- `ShareApolloGame`

### service/netgameApi.py（9）
- `GetCommonConfig`
- `GetServerId`
- `GetServerLoadedModsById`
- `GetServerLoadedModsByType`
- `GetServiceConfig`
- `RegisterOpCommand`
- `ResponseOpCommandFail`
- `ResponseOpCommandSuccess`
- `UnRegisterOpCommand`

### apolloCommon/mysqlPool.py（8）
- `AsyncExecuteFunctionWithOrderKey`
- `AsyncExecuteWithOrderKey`
- `AsyncExecutemanyWithOrderKey`
- `AsyncInsertOneWithOrderKey`
- `AsyncQueryWithOrderKey`
- `InitDB`
- `SyncFetchAll`
- `SyncInsert`

### mod/common/utils/mcmath.py（8）
- `Matrix.DecomposeByQuaternion`
- `Matrix.QuaternionToMatrix`
- `Matrix.SetListData`
- `Quaternion.EulerAnglesZYX`
- `Quaternion.HasRotation`
- `Quaternion.LookDirection`
- `Quaternion.RotationTo`
- `Quaternion.wxyz`

### apolloCommon/extraRedisPool.py（7）
- `AsyncDelete`
- `AsyncFuncWithKey`
- `AsyncGet`
- `AsyncHgetall`
- `AsyncMget`
- `AsyncSet`
- `InitDB`

### apolloCommon/redisPool.py（7）
- `AsyncDelete`
- `AsyncFuncWithKey`
- `AsyncGet`
- `AsyncHgetall`
- `AsyncMget`
- `AsyncSet`
- `InitDB`

### mod/server/system/serviceSystem.py（6）
- `ServiceSystem.NotifyToServerNode`
- `ServiceSystem.RegisterRpcMethod`
- `ServiceSystem.RegisterRpcMethodForMod`
- `ServiceSystem.RequestToService`
- `ServiceSystem.RequestToServiceMod`
- `ServiceSystem.ResponseToServer`

### service/serverManager.py（6）
- `GetServerIdsByServerType`
- `GetServerProtocolVersion`
- `GetServerType`
- `GetServersStatus`
- `IsConnectedServer`
- `ResetServer`

### mod/client/plugin/illustratedBook/bookManager.py（4）
- `BookManager.GetBookCls`
- `BookManager.GetCategoryCls`
- `BookManager.GetEntryCls`
- `BookManager.GetPageGroupCls`

### mod/server/system/masterSystem.py（4）
- `MasterSystem.NotifyToServerNode`
- `MasterSystem.RegisterRpcMethod`
- `MasterSystem.RequestToService`
- `MasterSystem.ResponseToServer`

### apolloCommon/extraMongoPool.py（3）
- `AsyncExecute`
- `AsyncExecuteWithOrderKey`
- `InitDB`

### apolloCommon/extraMysqlPool.py（3）
- `AsyncExecuteWithOrderKey`
- `AsyncQueryWithOrderKey`
- `InitDB`

### apolloCommon/mongoPool.py（3）
- `AsyncExecute`
- `AsyncExecuteWithOrderKey`
- `InitDB`

### master/masterHttp.py（3）
- `RegisterMasterHttp`
- `SendHttpRequestToService`
- `SendHttpResponse`

### service/serviceHttp.py（3）
- `RegisterServiceHttp`
- `SendHttpRequestToMaster`
- `SendHttpResponse`

### apolloCommon/workerPool.py（2）
- `ForkNewPool`
- `MainPool.EmitOrder`

### mod/client/ui/controls/baseUIControl.py（2）
- `BaseUIControl.FullPath`
- `BaseUIControl.GetLayer`

### mod/client/ui/CustomUIControlProxy.py（2）
- `CustomUIControlProxy.GetCustomData`
- `CustomUIControlProxy.GetCustomUIControl`

### mod/client/ui/NativeScreenManager.py（2）
- `NativeScreenManager.RegisterCustomControl`
- `NativeScreenManager.UnRegisterCustomControl`

### lobby/netgameApi.py（1）
- `SetCityMode`

### mod/client/ui/richText.py（1）
- `RichTextItem.clearRichText`

### mod/server/gamePlay/AI/customGoal.py（1）
- `CustomGoal.OnArgsChanged`

## 二、名字在文档出现过、但 API 索引未收录的接口（441 个可调用项）

这部分先给出按模块的数量和示例；完整 441 个可调用项列在文末的折叠区，同时保存在 `undocumented-apis.json`。

| 模块 | 数量 | 示例 |
| --- | ---: | --- |
| `mod/server/component/engineCompFactoryServer.py` | 72 | `EngineCompFactoryServer.CreateAchievement`、`EngineCompFactoryServer.CreateAction`、`EngineCompFactoryServer.CreateActorCollidable`、`EngineCompFactoryServer.CreateActorLoot`、`EngineCompFactoryServer.CreateActorMotion`、`EngineCompFactoryServer.CreateActorOwner` 等 |
| `mod/client/component/engineCompFactoryClient.py` | 59 | `EngineCompFactoryClient.CreateAchievement`、`EngineCompFactoryClient.CreateAction`、`EngineCompFactoryClient.CreateActorMotion`、`EngineCompFactoryClient.CreateActorRender`、`EngineCompFactoryClient.CreateAttr`、`EngineCompFactoryClient.CreateAuxValue` 等 |
| `mod/common/utils/mcmath.py` | 52 | `Clamp`、`Matrix.Copy`、`Matrix.Create`、`Matrix.CreateEye`、`Matrix.Decompose`、`Matrix.Eye` 等 |
| `mod/client/plugin/illustratedBook/comp/baseComp.py` | 33 | `BaseComp.AlignBottomToY`、`BaseComp.AlignCenterToPosition`、`BaseComp.AlignCenterToX`、`BaseComp.AlignCenterToY`、`BaseComp.AlignLeftToX`、`BaseComp.AlignRightToX` 等 |
| `mod/client/plugin/generalSetting/SettingInst.py` | 32 | `SettingInst.AddButton`、`SettingInst.AddDropDown`、`SettingInst.AddInput`、`SettingInst.AddSlider`、`SettingInst.AddText`、`SettingInst.AddToggle` 等 |
| `mod/client/plugin/illustratedBook/bookManager.py` | 18 | `BookManager.AddPageType`、`BookManager.GetBaseCompCls`、`BookManager.GetBasePageCls`、`BookManager.GetBookConfig`、`BookManager.GetBookInstance`、`BookManager.GetButtonCompCls` 等 |
| `mod/client/plugin/illustratedBook/page/basePage.py` | 13 | `BasePage.AddComps`、`BasePage.Bottom`、`BasePage.Call`、`BasePage.Center`、`BasePage.GetPageGroup`、`BasePage.GetPosition` 等 |
| `mod/client/ui/miniMapBaseScreen.py` | 12 | `MiniMapBaseScreen.AddEntityMarker`、`MiniMapBaseScreen.AddEntityTextMarker`、`MiniMapBaseScreen.AddStaticMarker`、`MiniMapBaseScreen.AddStaticTextMarker`、`MiniMapBaseScreen.RemoveEntityMarker`、`MiniMapBaseScreen.RemoveEntityTextMarker` 等 |
| `mod/server/component/blockInfoCompServer.py` | 10 | `BlockInfoComponentServer.GetBlockEntityData`、`BlockInfoComponentServer.ListenOnBlockRemoveEvent`、`BlockInfoComponentServer.RegisterOnEntityInside`、`BlockInfoComponentServer.RegisterOnStandOn`、`BlockInfoComponentServer.RegisterOnStepOff`、`BlockInfoComponentServer.RegisterOnStepOn` 等 |
| `mod/client/plugin/illustratedBook/bookInstance/preset/normalBook.py` | 9 | `NormalBook.GetBook`、`NormalBook.GetCategory`、`NormalBook.GetCurrentJsonData`、`NormalBook.GetEntry`、`NormalBook.GetOriginJsonData`、`NormalBook.LockCategory` 等 |
| `mod/client/component/blockInfoCompClient.py` | 8 | `BlockInfoComponentClient.RegisterOnEntityInside`、`BlockInfoComponentClient.RegisterOnStandOn`、`BlockInfoComponentClient.RegisterOnStepOff`、`BlockInfoComponentClient.RegisterOnStepOn`、`BlockInfoComponentClient.UnRegisterOnEntityInside`、`BlockInfoComponentClient.UnRegisterOnStandOn` 等 |
| `mod/server/gamePlay/AI/customGoal.py` | 8 | `CustomGoal.CanBeInterrupted`、`CustomGoal.CanContinueToUse`、`CustomGoal.CanUse`、`CustomGoal.GetArgs`、`CustomGoal.GetEntityId`、`CustomGoal.Start` 等 |
| `mod/server/component/playerCompServer.py` | 7 | `PlayerCompServer.ClearDefinedLevelUpCost`、`PlayerCompServer.ClosePlayerCritBox`、`PlayerCompServer.ClosePlayerHitBlockDetection`、`PlayerCompServer.ClosePlayerHitMobDetection`、`PlayerCompServer.OpenPlayerCritBox`、`PlayerCompServer.OpenPlayerHitBlockDetection` 等 |
| `mod/client/plugin/illustratedBook/group/preset/category.py` | 6 | `Category.GetParent`、`Category.GetProgressValue`、`Category.GetSons`、`Category.Lock`、`Category.Unlock`、`Category.isLocked` |
| `apolloCommon/commonNetgameApi.py` | 5 | `AddRepeatedTimer`、`AddTimer`、`CancelTimer`、`CheckNameValid`、`CheckWordsValid` |
| `mod/client/plugin/illustratedBook/comp/preset/buttonComp.py` | 5 | `ButtonComp.SetAlpha`、`ButtonComp.SetDataBeforeShow`、`ButtonComp.SetTextAlpha`、`ButtonComp.SetTextColor`、`ButtonComp.SetTextSize` |
| `mod/client/ui/CustomUIScreenProxy.py` | 5 | `CustomUIScreenProxy.GetScreenName`、`CustomUIScreenProxy.GetScreenNode`、`CustomUIScreenProxy.OnCreate`、`CustomUIScreenProxy.OnDestroy`、`CustomUIScreenProxy.OnTick` |
| `mod/common/mod.py` | 5 | `Mod.Binding`、`Mod.DestroyClient`、`Mod.DestroyServer`、`Mod.InitClient`、`Mod.InitServer` |
| `mod/server/system/masterSystem.py` | 5 | `MasterSystem.CreateEventData`、`MasterSystem.DefineEvent`、`MasterSystem.ListenForEvent`、`MasterSystem.UnDefineEvent`、`MasterSystem.UnListenForEvent` |
| `mod/server/system/serviceSystem.py` | 5 | `ServiceSystem.CreateEventData`、`ServiceSystem.DefineEvent`、`ServiceSystem.ListenForEvent`、`ServiceSystem.UnDefineEvent`、`ServiceSystem.UnListenForEvent` |
| `mod/client/component/playerCompClient.py` | 4 | `PlayerCompClient.ClosePlayerHitBlockDetection`、`PlayerCompClient.ClosePlayerHitMobDetection`、`PlayerCompClient.OpenPlayerHitBlockDetection`、`PlayerCompClient.OpenPlayerHitMobDetection` |
| `mod/client/plugin/illustratedBook/group/preset/entry.py` | 4 | `Entry.GetParent`、`Entry.Lock`、`Entry.Unlock`、`Entry.isLocked` |
| `mod/client/ui/richText.py` | 4 | `RichTextItem.readRichText`、`RichTextItem.registerButtonItemClickCallback`、`RichTextItem.registerLinkItemClickCallback`、`RichTextItem.registerRichTextFinishCallback` |
| `lobbyGame/netgameApi.py` | 3 | `GetPlayerUid`、`TransferToOtherServer`、`TransferToOtherServerById` |
| `mod/client/component/blockUseEventWhiteListCompClient.py` | 3 | `BlockUseEventWhiteListComponentClient.AddBlockItemListenForUseEvent`、`BlockUseEventWhiteListComponentClient.ClearAllListenForBlockUseEventItems`、`BlockUseEventWhiteListComponentClient.RemoveBlockItemListenForUseEvent` |
| `mod/client/plugin/illustratedBook/comp/preset/textComp.py` | 3 | `TextComp.SetAlpha`、`TextComp.SetColor`、`TextComp.SetDataBeforeShow` |
| `mod/client/plugin/illustratedBook/group/pageGroup.py` | 3 | `PageGroup.GetAddr`、`PageGroup.GetPages`、`PageGroup.GetPagesCount` |
| `mod/client/ui/CustomUIControlProxy.py` | 3 | `CustomUIControlProxy.OnCreate`、`CustomUIControlProxy.OnDestroy`、`CustomUIControlProxy.OnTick` |
| `mod/client/ui/NativeScreenManager.py` | 3 | `NativeScreenManager.RegisterScreenProxy`、`NativeScreenManager.UnRegisterScreenProxy`、`instance` |
| `mod/server/component/blockUseEventWhiteListCompServer.py` | 3 | `BlockUseEventWhiteListComponentServer.AddBlockItemListenForUseEvent`、`BlockUseEventWhiteListComponentServer.ClearAllListenForBlockUseEventItems`、`BlockUseEventWhiteListComponentServer.RemoveBlockItemListenForUseEvent` |
| `mod/server/component/featureCompServer.py` | 3 | `FeatureCompServer.AddNeteaseFeatureWhiteList`、`FeatureCompServer.ClearAllNeteaseFeatureWhiteList`、`FeatureCompServer.RemoveNeteaseFeatureWhiteList` |
| `mod/client/plugin/illustratedBook/comp/preset/imageComp.py` | 2 | `ImageComp.SetAlpha`、`ImageComp.SetDataBeforeShow` |
| `mod/client/plugin/illustratedBook/group/preset/book.py` | 2 | `Book.GetProgressValue`、`Book.GetSons` |
| `mod/client/plugin/illustratedBook/page/preset/titlePage.py` | 2 | `TitlePage.LayoutTitle`、`TitlePage.SetTitleData` |
| `mod/client/ui/viewBinder.py` | 2 | `ViewBinder.binding`、`ViewBinder.binding_collection` |
| `mod/common/component/baseComponent.py` | 2 | `BaseComponent.Destroy`、`BaseComponent.GetEntityId` |
| `mod/common/system/baseSystem.py` | 2 | `BaseSystem.Destroy`、`BaseSystem.Update` |
| `mod/server/component/dimensionCompServer.py` | 2 | `DimensionCompServer.RegisterEntityAOIEvent`、`DimensionCompServer.UnRegisterEntityAOIEvent` |
| `mod/server/component/gameCompServer.py` | 2 | `GameComponentServer.CloseMobHitBlockDetection`、`GameComponentServer.OpenMobHitBlockDetection` |
| `mod/server/extraMasterApi.py` | 2 | `GetSystem`、`RegisterSystem` |
| `mod/server/extraServiceApi.py` | 2 | `GetSystem`、`RegisterSystem` |
| `service/netgameApi.py` | 2 | `StartRecordEvent`、`StopRecordEvent` |
| `apolloCommon/extraMongoPool.py` | 1 | `Finish` |
| `apolloCommon/extraMysqlPool.py` | 1 | `Finish` |
| `apolloCommon/extraRedisPool.py` | 1 | `Finish` |
| `apolloCommon/mongoPool.py` | 1 | `Finish` |
| `apolloCommon/mysqlPool.py` | 1 | `Finish` |
| `apolloCommon/redisPool.py` | 1 | `Finish` |
| `apolloCommon/workerPool.py` | 1 | `MainPool.Finish` |
| `mod/client/component/frameAniSkeletonBindComp.py` | 1 | `FrameAniSkeletonBindComp.Bind` |
| `mod/client/component/particleSkeletonBindComp.py` | 1 | `ParticleSkeletonBindComp.Bind` |
| `mod/client/plugin/illustratedBook/comp/preset/entityComp.py` | 1 | `EntityComp.SetDataBeforeShow` |
| `mod/client/plugin/illustratedBook/comp/preset/highlightComp.py` | 1 | `HighlightComp.SetDataBeforeShow` |
| `mod/client/plugin/illustratedBook/comp/preset/progressBarComp.py` | 1 | `ProgressBarComp.SetDataBeforeShow` |
| `mod/client/plugin/illustratedBook/comp/preset/tableRecipeComp.py` | 1 | `TableRecipeComp.SetDataBeforeShow` |
| `mod/server/extraServerApi.py` | 1 | `AddEntityTickEventWhiteList` |

## 三、文档完全未提及的类

在 `docs/input` 的 Markdown 和 `docs/**/*.json` 中按完整类名检索，以下类名全部 0 命中：

- `BlockEntityData`
- `MainPool`
- `MasterSystem`
- `NativeScreenRegisterData`
- `PistonFacing`
- `ServerEvent`
- `ServiceSystem`
- `_MinecraftEnumModule`（私有/实现包装类）
- `__NativeScreenManagerModule`（私有/实现包装类）

其中 `ServerEvent` 是 `lobbyGame/master/service` 三个内部事件常量类的类名；其事件成员见下一节。

## 四、文档未写的内部服务端事件

以下 25 个事件定义在补全库的 `lobbyGame/serverEvent.py`、`master/serverEvent.py`、`service/serverEvent.py` 的 `ServerEvent` 类中，但不在 `docs/events.json`，也在 docs/input Markdown 中 0 命中。事件说明和参数来自这些文件里的 docstring。

| 事件 | 定义模块 | 说明 | 参数 |
| --- | --- | --- | --- |
| `MasterConnectStatusEvent` | `lobbyGame/serverEvent` | 事件的定义。 master成功连接到当前服务器事件 | isConnect:int, serverId:int |
| `MasterForceShutDownEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，强制关闭当前服务器时会触发本事件 | — |
| `MasterGraceShutDownEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，优雅关闭当前服务器时会触发本事件 | — |
| `MasterResponseTransferFailServerEvent` | `lobbyGame/serverEvent` | 转服失败事件，当玩家试图转服时，没有符合条件的目标服务器时抛出此事件 | uid:int/long, reason:int |
| `MasterResponseTransferSucServerEvent` | `lobbyGame/serverEvent` | 转服成功事件，当玩家试图转服时，成功定位到可转服的目标服务器时抛出此事件 | uid:int/long |
| `ReloadCommonConfigEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，公共配置发生变化时触发本事件，注意只有与本服相关配置发生变化时才会触发本事件，比如日志等级 | — |
| `ServerGetPlayerLockEvent` | `lobbyGame/serverEvent` | 玩家登录到lobby/game过程中，获取玩家在线锁事件。事件触发时，玩家还处于开始登录阶段， 还没有下载行为包，且没有在地图中出生。在线锁实质是redis中记录的玩家在线信息，redis key格式 是“user:online: + netease uid”，它是个hash表，包含两个hash key:serverid,proxyid | uid:int/long, serverId:int, proxyId:int |
| `ServerPlayerBornPosEvent` | `lobbyGame/serverEvent` | 创建玩家对象过程中，设置玩家出生位置时触发本事件 | userId:int, dimensionId:int, posx:int, posy:int, posz:int, deltax:int, deltay:int, deltaz:int, rotx:int, roty:int, ret:bool, retRespawn:bool |
| `ServerReleasePlayerLockEvent` | `lobbyGame/serverEvent` | 玩家下线过程中，释放在redis中的玩家在线锁事件。事件触发时，客户端同服务端断开了连接，玩 家数据已经保存到地图，玩家已经不存在于mc的世界中。在线锁实质是redis中记录的玩家在线信息， redis key格式是“user:online: + netease uid”，它是个hash表，包含两个hash key:serverid,proxyid | uid:int/long |
| `ServerReleasePlayerLockOnShutDownEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，游戏强制关闭过程中，玩家强制下线时触发本事件。事件回调函数需要释放在redis中的 玩家的在线锁 | idx:int, uid:int/long |
| `ServerWillShutDownEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，游戏即将强制关闭触发本事件。事件回调函数需要好清理和存档工作，同时终止或强制join所有异步线程 | — |
| `ServiceConnectEvent` | `lobbyGame/serverEvent` | service与lobby/game的成功建立连接事件 | serverId:int, serviceType:str |
| `ServiceDisconnectEvent` | `lobbyGame/serverEvent` | service与lobby/game断开连接事件 | serverId:int |
| `ServiceRegisterModuleEvent` | `lobbyGame/serverEvent` | 不建议开发者使用，service向lobby/game注册module | serverId:int, moduleName:str |
| `NetGameCommonConfChangeEvent` | `master/serverEvent, service/serverEvent` | 事件的定义。 公共配置发生变化时触发，具体包括：新增或删服服务器；服务器相关配置变化；日志等级发生变化 | — |
| `PlayerLoginServerEvent` | `master/serverEvent` | 玩家开始登陆事件，此时master开始给玩家分配lobby/game，可以区分玩家是登录还是切服 | serverId:int, uid:int/long, protocolVersionint            协议版本号, isTransfer:bool, isReconnect:bool, isPeUser:bool |
| `PlayerLogoutServerEvent` | `master/serverEvent` | 玩家登出时触发，玩家在lobby/game下载行为包的过程中退出也会触发该事件，可以以区分玩家是登出还是切服 | serverId:int, uid:int/long, isTransfer:bool |
| `PlayerTransferServerEvent` | `master/serverEvent` | 玩家开始切服事件，此时master开始为玩家准备服务器，玩家还没切服完毕，后续可能切服失败 | serverId:int, uid:int/long, targetServerId:int, targetServerTypestr            目标服务器类型，比如"game"或"lobby"。若targetServerId为0，则会从目标类型的多个服务器中随机选一个，作为目标服务器, protocolVersionint            协议版本号, transferParam:str |
| `ResetGamesBeginEvent` | `master/serverEvent` | 开始重置lobby/game事件。具体可以参见API【ResetServer】 | serverId:int |
| `ResetGamesEndEvent` | `master/serverEvent` | 重置lobby/game结束事件。本事件只是表示重置完成了，但是服务器可能还未完成初始化。具体可以参见API【ResetServer】 | serverId:int, bSuccess:bool |
| `RollingCloseServersEndEvent` | `master/serverEvent` | 使用RollingCloseServersEndEvent滚动关服结束事件。 | request:str, response:str, suc:bool |
| `RollingUpdateServersEndEvent` | `master/serverEvent` | 使用RollingUpdateServers滚动更新服务器结束事件。 | request:str, response:str, suc:bool |
| `ServerConnectedEvent` | `master/serverEvent, service/serverEvent` | lobby/game/proxy成功建立连接时触发 | serverId:int, protocolVersionint            协议版本号 |
| `ServerDisconnectEvent` | `master/serverEvent, service/serverEvent` | lobby/game/proxy断开连接时触发 | serverId:int |
| `UpdateServerStatusEvent` | `service/serverEvent` | lobby/game/proxy状态发生变化时触发 | dict类型，key：str，服务器id的字符串，value：str，服务器状态字符串。服务器状态如下：‘1’就绪状态，‘2’停止状态，‘3’ 准备状态。服务器状态为'1'时，服务器才可用，其他状态下，服务器不可用。 |

补充：

- `StoreBuySuccServerEvent` 是这组事件里唯一一个文档里已有的，因此不计入 25 个。
- 官方包独有、nyrev 已删除的 `Preset/Parts/PartEvent.py` 定义了 `OnTriggerEntityEnter`、`OnTriggerEntityExit`、`OnTriggerEntityStay`；它们在 `input/14-预设玩法编程/...` 有文档，不属于“文档没写”。
- 反向对照：官方文档 302 个唯一事件在 nyrev 中全部没有符号化；QuModLibs 的 `EventRegistry` 有 296 个事件类，全部是文档事件的子集，缺 `PhysXPostSimulateClientEvent`、`PhysXPreSimulateClientEvent`、`PhysXJointBreakServerEvent`、`PhysXPostSimulateServerEvent`、`PhysXPreSimulateServerEvent`、`RoomHostChangedServerEvent`。

## 五、产物

- `undocumented-apis.json`：641 个未进 API 索引的公开可调用项、两类拆分、类缺口；
- `undocumented-events.json`：25 个未文档化事件的模块、类路径、docstring 说明和参数；
- `undoc-name-scan.json`：504 个名字的全文检索结果（341 出现 / 163 未出现）；
- `undoc-candidates.json`：相对 API 索引的全部未收录公开可调用项和类。

<details>
<summary>附录：名字出现过但 API 索引未收录的 441 个可调用项</summary>

**`mod/server/component/engineCompFactoryServer.py`**（72）
- `EngineCompFactoryServer.CreateAchievement`
- `EngineCompFactoryServer.CreateAction`
- `EngineCompFactoryServer.CreateActorCollidable`
- `EngineCompFactoryServer.CreateActorLoot`
- `EngineCompFactoryServer.CreateActorMotion`
- `EngineCompFactoryServer.CreateActorOwner`
- `EngineCompFactoryServer.CreateActorPushable`
- `EngineCompFactoryServer.CreateAiCommand`
- `EngineCompFactoryServer.CreateAttr`
- `EngineCompFactoryServer.CreateAuxValue`
- `EngineCompFactoryServer.CreateBiome`
- `EngineCompFactoryServer.CreateBlock`
- `EngineCompFactoryServer.CreateBlockEntity`
- `EngineCompFactoryServer.CreateBlockEntityData`
- `EngineCompFactoryServer.CreateBlockInfo`
- `EngineCompFactoryServer.CreateBlockState`
- `EngineCompFactoryServer.CreateBlockUseEventWhiteList`
- `EngineCompFactoryServer.CreateBreath`
- `EngineCompFactoryServer.CreateBulletAttributes`
- `EngineCompFactoryServer.CreateChatExtension`
- `EngineCompFactoryServer.CreateChestBlock`
- `EngineCompFactoryServer.CreateChunkSource`
- `EngineCompFactoryServer.CreateCollisionBox`
- `EngineCompFactoryServer.CreateCommand`
- `EngineCompFactoryServer.CreateControlAi`
- `EngineCompFactoryServer.CreateDimension`
- `EngineCompFactoryServer.CreateDomainGame`
- `EngineCompFactoryServer.CreateEffect`
- `EngineCompFactoryServer.CreateEngineType`
- `EngineCompFactoryServer.CreateEntityComponent`
- `EngineCompFactoryServer.CreateEntityDefinitions`
- `EngineCompFactoryServer.CreateEntityEvent`
- `EngineCompFactoryServer.CreateExp`
- `EngineCompFactoryServer.CreateExplosion`
- `EngineCompFactoryServer.CreateExtraData`
- `EngineCompFactoryServer.CreateFeature`
- `EngineCompFactoryServer.CreateFishingLine`
- `EngineCompFactoryServer.CreateFly`
- `EngineCompFactoryServer.CreateGame`
- `EngineCompFactoryServer.CreateGravity`
- `EngineCompFactoryServer.CreateHttp`
- `EngineCompFactoryServer.CreateHurt`
- `EngineCompFactoryServer.CreateInteract`
- `EngineCompFactoryServer.CreateItem`
- `EngineCompFactoryServer.CreateItemBanned`
- `EngineCompFactoryServer.CreateLobbyGame`
- `EngineCompFactoryServer.CreateLoot`
- `EngineCompFactoryServer.CreateLv`
- `EngineCompFactoryServer.CreateMobSpawn`
- `EngineCompFactoryServer.CreateModAttr`
- `EngineCompFactoryServer.CreateModel`
- `EngineCompFactoryServer.CreateMoveTo`
- `EngineCompFactoryServer.CreateMsg`
- `EngineCompFactoryServer.CreateName`
- `EngineCompFactoryServer.CreatePersistence`
- `EngineCompFactoryServer.CreatePet`
- `EngineCompFactoryServer.CreatePhysx`
- `EngineCompFactoryServer.CreatePlayer`
- `EngineCompFactoryServer.CreatePortal`
- `EngineCompFactoryServer.CreatePos`
- `EngineCompFactoryServer.CreateProjectile`
- `EngineCompFactoryServer.CreateQueryVariable`
- `EngineCompFactoryServer.CreateRecipe`
- `EngineCompFactoryServer.CreateRedStone`
- `EngineCompFactoryServer.CreateRide`
- `EngineCompFactoryServer.CreateRot`
- `EngineCompFactoryServer.CreateScale`
- `EngineCompFactoryServer.CreateShareables`
- `EngineCompFactoryServer.CreateTag`
- `EngineCompFactoryServer.CreateTame`
- `EngineCompFactoryServer.CreateTime`
- `EngineCompFactoryServer.CreateWeather`

**`mod/client/component/engineCompFactoryClient.py`**（59）
- `EngineCompFactoryClient.CreateAchievement`
- `EngineCompFactoryClient.CreateAction`
- `EngineCompFactoryClient.CreateActorMotion`
- `EngineCompFactoryClient.CreateActorRender`
- `EngineCompFactoryClient.CreateAttr`
- `EngineCompFactoryClient.CreateAuxValue`
- `EngineCompFactoryClient.CreateBiome`
- `EngineCompFactoryClient.CreateBlock`
- `EngineCompFactoryClient.CreateBlockGeometry`
- `EngineCompFactoryClient.CreateBlockInfo`
- `EngineCompFactoryClient.CreateBlockUseEventWhiteList`
- `EngineCompFactoryClient.CreateBrightness`
- `EngineCompFactoryClient.CreateCamera`
- `EngineCompFactoryClient.CreateChunkSource`
- `EngineCompFactoryClient.CreateCollisionBox`
- `EngineCompFactoryClient.CreateConfigClient`
- `EngineCompFactoryClient.CreateCustomAudio`
- `EngineCompFactoryClient.CreateDevice`
- `EngineCompFactoryClient.CreateDimension`
- `EngineCompFactoryClient.CreateDrawing`
- `EngineCompFactoryClient.CreateEffect`
- `EngineCompFactoryClient.CreateEngineEffectBindControl`
- `EngineCompFactoryClient.CreateEngineType`
- `EngineCompFactoryClient.CreateFishingLine`
- `EngineCompFactoryClient.CreateFog`
- `EngineCompFactoryClient.CreateFrameAniControl`
- `EngineCompFactoryClient.CreateFrameAniEntityBind`
- `EngineCompFactoryClient.CreateFrameAniSkeletonBind`
- `EngineCompFactoryClient.CreateFrameAniTrans`
- `EngineCompFactoryClient.CreateGame`
- `EngineCompFactoryClient.CreateHealth`
- `EngineCompFactoryClient.CreateItem`
- `EngineCompFactoryClient.CreateModAttr`
- `EngineCompFactoryClient.CreateModel`
- `EngineCompFactoryClient.CreateName`
- `EngineCompFactoryClient.CreateNeteaseShop`
- `EngineCompFactoryClient.CreateNeteaseWindow`
- `EngineCompFactoryClient.CreateOperation`
- `EngineCompFactoryClient.CreateParticleControl`
- `EngineCompFactoryClient.CreateParticleEntityBind`
- `EngineCompFactoryClient.CreateParticleSkeletonBind`
- `EngineCompFactoryClient.CreateParticleSystem`
- `EngineCompFactoryClient.CreateParticleTrans`
- `EngineCompFactoryClient.CreatePhysx`
- `EngineCompFactoryClient.CreatePlayer`
- `EngineCompFactoryClient.CreatePlayerAnim`
- `EngineCompFactoryClient.CreatePlayerView`
- `EngineCompFactoryClient.CreatePos`
- `EngineCompFactoryClient.CreatePostProcess`
- `EngineCompFactoryClient.CreateQueryVariable`
- `EngineCompFactoryClient.CreateRecipe`
- `EngineCompFactoryClient.CreateRide`
- `EngineCompFactoryClient.CreateRot`
- `EngineCompFactoryClient.CreateSkyRender`
- `EngineCompFactoryClient.CreateTame`
- `EngineCompFactoryClient.CreateTextBoard`
- `EngineCompFactoryClient.CreateTextNotifyClient`
- `EngineCompFactoryClient.CreateTime`
- `EngineCompFactoryClient.CreateVirtualWorld`

**`mod/common/utils/mcmath.py`**（52）
- `Clamp`
- `Matrix.Copy`
- `Matrix.Create`
- `Matrix.CreateEye`
- `Matrix.Decompose`
- `Matrix.Eye`
- `Matrix.FromEulerXYZ`
- `Matrix.Inverse`
- `Matrix.SetData`
- `Matrix.ToEulerXYZ`
- `Matrix.ToQuaternion`
- `Matrix.Transpose`
- `Matrix.col`
- `Matrix.matrix4_multiply`
- `Matrix.row`
- `Quaternion.AngleAxis`
- `Quaternion.Conjugate`
- `Quaternion.Cross`
- `Quaternion.Dot`
- `Quaternion.Euler`
- `Quaternion.EulerAngles`
- `Quaternion.Inverse`
- `Quaternion.Length`
- `Quaternion.LengthSquared`
- `Quaternion.Normalize`
- `Quaternion.Normalized`
- `Quaternion.ToTuple`
- `Quaternion.pitch`
- `Quaternion.roll`
- `Quaternion.w`
- `Quaternion.x`
- `Quaternion.y`
- `Quaternion.yaw`
- `Quaternion.z`
- `Vector3.Backward`
- `Vector3.Cross`
- `Vector3.Dot`
- `Vector3.Down`
- `Vector3.Forward`
- `Vector3.Left`
- `Vector3.Length`
- `Vector3.LengthSquared`
- `Vector3.Normalize`
- `Vector3.Normalized`
- `Vector3.One`
- `Vector3.Right`
- `Vector3.Set`
- `Vector3.ToTuple`
- `Vector3.Up`
- `Vector3.x`
- `Vector3.y`
- `Vector3.z`

**`mod/client/plugin/illustratedBook/comp/baseComp.py`**（33）
- `BaseComp.AlignBottomToY`
- `BaseComp.AlignCenterToPosition`
- `BaseComp.AlignCenterToX`
- `BaseComp.AlignCenterToY`
- `BaseComp.AlignLeftToX`
- `BaseComp.AlignRightToX`
- `BaseComp.AlignTopToY`
- `BaseComp.Bottom`
- `BaseComp.Call`
- `BaseComp.Center`
- `BaseComp.GetNodeCenterGlobal`
- `BaseComp.GetPage`
- `BaseComp.GetPosition`
- `BaseComp.GetRootUINode`
- `BaseComp.GetSize`
- `BaseComp.HasRootUINode`
- `BaseComp.Hide`
- `BaseComp.Left`
- `BaseComp.MoveToX`
- `BaseComp.MoveToY`
- `BaseComp.MoveX`
- `BaseComp.MoveY`
- `BaseComp.Reset`
- `BaseComp.Right`
- `BaseComp.SetLayer`
- `BaseComp.SetNodeOffset`
- `BaseComp.SetNodeSize`
- `BaseComp.SetNodeText`
- `BaseComp.SetNodeTextFontSize`
- `BaseComp.SetPosition`
- `BaseComp.SetSize`
- `BaseComp.Show`
- `BaseComp.Top`

**`mod/client/plugin/generalSetting/SettingInst.py`**（32）
- `SettingInst.AddButton`
- `SettingInst.AddDropDown`
- `SettingInst.AddInput`
- `SettingInst.AddSlider`
- `SettingInst.AddText`
- `SettingInst.AddToggle`
- `SettingInst.Clear`
- `SettingInst.GetAutoPriority`
- `SettingInst.GetButtonText`
- `SettingInst.GetDropDownDefault`
- `SettingInst.GetDropDownValue`
- `SettingInst.GetFormatData`
- `SettingInst.GetInputDefault`
- `SettingInst.GetInputValue`
- `SettingInst.GetModId`
- `SettingInst.GetSettingsControl`
- `SettingInst.GetSliderDefault`
- `SettingInst.GetSliderValue`
- `SettingInst.GetText`
- `SettingInst.GetToggleDefault`
- `SettingInst.GetToggleValue`
- `SettingInst.SetButtonText`
- `SettingInst.SetDropDownDefault`
- `SettingInst.SetDropDownValue`
- `SettingInst.SetInputDefault`
- `SettingInst.SetInputValue`
- `SettingInst.SetLockSettingComp`
- `SettingInst.SetSliderDefault`
- `SettingInst.SetSliderValue`
- `SettingInst.SetText`
- `SettingInst.SetToggleDefault`
- `SettingInst.SetToggleValue`

**`mod/client/plugin/illustratedBook/bookManager.py`**（18）
- `BookManager.AddPageType`
- `BookManager.GetBaseCompCls`
- `BookManager.GetBasePageCls`
- `BookManager.GetBookConfig`
- `BookManager.GetBookInstance`
- `BookManager.GetButtonCompCls`
- `BookManager.GetEntityCompCls`
- `BookManager.GetHighlightCompCls`
- `BookManager.GetImageCompCls`
- `BookManager.GetOpeningBookInstance`
- `BookManager.GetProgressBarCompCls`
- `BookManager.GetTableRecipeCompCls`
- `BookManager.GetTextCompCls`
- `BookManager.GetTitlePageCls`
- `BookManager.HideMsg`
- `BookManager.ShowMsg`
- `BookManager.To`
- `BookManager.UpdateScreen`

**`mod/client/plugin/illustratedBook/page/basePage.py`**（13）
- `BasePage.AddComps`
- `BasePage.Bottom`
- `BasePage.Call`
- `BasePage.Center`
- `BasePage.GetPageGroup`
- `BasePage.GetPosition`
- `BasePage.GetSize`
- `BasePage.Hide`
- `BasePage.Left`
- `BasePage.ResetCompsPosition`
- `BasePage.Right`
- `BasePage.Show`
- `BasePage.Top`

**`mod/client/ui/miniMapBaseScreen.py`**（12）
- `MiniMapBaseScreen.AddEntityMarker`
- `MiniMapBaseScreen.AddEntityTextMarker`
- `MiniMapBaseScreen.AddStaticMarker`
- `MiniMapBaseScreen.AddStaticTextMarker`
- `MiniMapBaseScreen.RemoveEntityMarker`
- `MiniMapBaseScreen.RemoveEntityTextMarker`
- `MiniMapBaseScreen.RemoveStaticMarker`
- `MiniMapBaseScreen.RemoveStaticTextMarker`
- `MiniMapBaseScreen.SetHighestY`
- `MiniMapBaseScreen.ZoomIn`
- `MiniMapBaseScreen.ZoomOut`
- `MiniMapBaseScreen.ZoomReset`

**`mod/server/component/blockInfoCompServer.py`**（10）
- `BlockInfoComponentServer.GetBlockEntityData`
- `BlockInfoComponentServer.ListenOnBlockRemoveEvent`
- `BlockInfoComponentServer.RegisterOnEntityInside`
- `BlockInfoComponentServer.RegisterOnStandOn`
- `BlockInfoComponentServer.RegisterOnStepOff`
- `BlockInfoComponentServer.RegisterOnStepOn`
- `BlockInfoComponentServer.UnRegisterOnEntityInside`
- `BlockInfoComponentServer.UnRegisterOnStandOn`
- `BlockInfoComponentServer.UnRegisterOnStepOff`
- `BlockInfoComponentServer.UnRegisterOnStepOn`

**`mod/client/plugin/illustratedBook/bookInstance/preset/normalBook.py`**（9）
- `NormalBook.GetBook`
- `NormalBook.GetCategory`
- `NormalBook.GetCurrentJsonData`
- `NormalBook.GetEntry`
- `NormalBook.GetOriginJsonData`
- `NormalBook.LockCategory`
- `NormalBook.LockEntry`
- `NormalBook.UnlockCategory`
- `NormalBook.UnlockEntry`

**`mod/client/component/blockInfoCompClient.py`**（8）
- `BlockInfoComponentClient.RegisterOnEntityInside`
- `BlockInfoComponentClient.RegisterOnStandOn`
- `BlockInfoComponentClient.RegisterOnStepOff`
- `BlockInfoComponentClient.RegisterOnStepOn`
- `BlockInfoComponentClient.UnRegisterOnEntityInside`
- `BlockInfoComponentClient.UnRegisterOnStandOn`
- `BlockInfoComponentClient.UnRegisterOnStepOff`
- `BlockInfoComponentClient.UnRegisterOnStepOn`

**`mod/server/gamePlay/AI/customGoal.py`**（8）
- `CustomGoal.CanBeInterrupted`
- `CustomGoal.CanContinueToUse`
- `CustomGoal.CanUse`
- `CustomGoal.GetArgs`
- `CustomGoal.GetEntityId`
- `CustomGoal.Start`
- `CustomGoal.Stop`
- `CustomGoal.Tick`

**`mod/server/component/playerCompServer.py`**（7）
- `PlayerCompServer.ClearDefinedLevelUpCost`
- `PlayerCompServer.ClosePlayerCritBox`
- `PlayerCompServer.ClosePlayerHitBlockDetection`
- `PlayerCompServer.ClosePlayerHitMobDetection`
- `PlayerCompServer.OpenPlayerCritBox`
- `PlayerCompServer.OpenPlayerHitBlockDetection`
- `PlayerCompServer.OpenPlayerHitMobDetection`

**`mod/client/plugin/illustratedBook/group/preset/category.py`**（6）
- `Category.GetParent`
- `Category.GetProgressValue`
- `Category.GetSons`
- `Category.Lock`
- `Category.Unlock`
- `Category.isLocked`

**`apolloCommon/commonNetgameApi.py`**（5）
- `AddRepeatedTimer`
- `AddTimer`
- `CancelTimer`
- `CheckNameValid`
- `CheckWordsValid`

**`mod/client/plugin/illustratedBook/comp/preset/buttonComp.py`**（5）
- `ButtonComp.SetAlpha`
- `ButtonComp.SetDataBeforeShow`
- `ButtonComp.SetTextAlpha`
- `ButtonComp.SetTextColor`
- `ButtonComp.SetTextSize`

**`mod/client/ui/CustomUIScreenProxy.py`**（5）
- `CustomUIScreenProxy.GetScreenName`
- `CustomUIScreenProxy.GetScreenNode`
- `CustomUIScreenProxy.OnCreate`
- `CustomUIScreenProxy.OnDestroy`
- `CustomUIScreenProxy.OnTick`

**`mod/common/mod.py`**（5）
- `Mod.Binding`
- `Mod.DestroyClient`
- `Mod.DestroyServer`
- `Mod.InitClient`
- `Mod.InitServer`

**`mod/server/system/masterSystem.py`**（5）
- `MasterSystem.CreateEventData`
- `MasterSystem.DefineEvent`
- `MasterSystem.ListenForEvent`
- `MasterSystem.UnDefineEvent`
- `MasterSystem.UnListenForEvent`

**`mod/server/system/serviceSystem.py`**（5）
- `ServiceSystem.CreateEventData`
- `ServiceSystem.DefineEvent`
- `ServiceSystem.ListenForEvent`
- `ServiceSystem.UnDefineEvent`
- `ServiceSystem.UnListenForEvent`

**`mod/client/component/playerCompClient.py`**（4）
- `PlayerCompClient.ClosePlayerHitBlockDetection`
- `PlayerCompClient.ClosePlayerHitMobDetection`
- `PlayerCompClient.OpenPlayerHitBlockDetection`
- `PlayerCompClient.OpenPlayerHitMobDetection`

**`mod/client/plugin/illustratedBook/group/preset/entry.py`**（4）
- `Entry.GetParent`
- `Entry.Lock`
- `Entry.Unlock`
- `Entry.isLocked`

**`mod/client/ui/richText.py`**（4）
- `RichTextItem.readRichText`
- `RichTextItem.registerButtonItemClickCallback`
- `RichTextItem.registerLinkItemClickCallback`
- `RichTextItem.registerRichTextFinishCallback`

**`lobbyGame/netgameApi.py`**（3）
- `GetPlayerUid`
- `TransferToOtherServer`
- `TransferToOtherServerById`

**`mod/client/component/blockUseEventWhiteListCompClient.py`**（3）
- `BlockUseEventWhiteListComponentClient.AddBlockItemListenForUseEvent`
- `BlockUseEventWhiteListComponentClient.ClearAllListenForBlockUseEventItems`
- `BlockUseEventWhiteListComponentClient.RemoveBlockItemListenForUseEvent`

**`mod/client/plugin/illustratedBook/comp/preset/textComp.py`**（3）
- `TextComp.SetAlpha`
- `TextComp.SetColor`
- `TextComp.SetDataBeforeShow`

**`mod/client/plugin/illustratedBook/group/pageGroup.py`**（3）
- `PageGroup.GetAddr`
- `PageGroup.GetPages`
- `PageGroup.GetPagesCount`

**`mod/client/ui/CustomUIControlProxy.py`**（3）
- `CustomUIControlProxy.OnCreate`
- `CustomUIControlProxy.OnDestroy`
- `CustomUIControlProxy.OnTick`

**`mod/client/ui/NativeScreenManager.py`**（3）
- `NativeScreenManager.RegisterScreenProxy`
- `NativeScreenManager.UnRegisterScreenProxy`
- `instance`

**`mod/server/component/blockUseEventWhiteListCompServer.py`**（3）
- `BlockUseEventWhiteListComponentServer.AddBlockItemListenForUseEvent`
- `BlockUseEventWhiteListComponentServer.ClearAllListenForBlockUseEventItems`
- `BlockUseEventWhiteListComponentServer.RemoveBlockItemListenForUseEvent`

**`mod/server/component/featureCompServer.py`**（3）
- `FeatureCompServer.AddNeteaseFeatureWhiteList`
- `FeatureCompServer.ClearAllNeteaseFeatureWhiteList`
- `FeatureCompServer.RemoveNeteaseFeatureWhiteList`

**`mod/client/plugin/illustratedBook/comp/preset/imageComp.py`**（2）
- `ImageComp.SetAlpha`
- `ImageComp.SetDataBeforeShow`

**`mod/client/plugin/illustratedBook/group/preset/book.py`**（2）
- `Book.GetProgressValue`
- `Book.GetSons`

**`mod/client/plugin/illustratedBook/page/preset/titlePage.py`**（2）
- `TitlePage.LayoutTitle`
- `TitlePage.SetTitleData`

**`mod/client/ui/viewBinder.py`**（2）
- `ViewBinder.binding`
- `ViewBinder.binding_collection`

**`mod/common/component/baseComponent.py`**（2）
- `BaseComponent.Destroy`
- `BaseComponent.GetEntityId`

**`mod/common/system/baseSystem.py`**（2）
- `BaseSystem.Destroy`
- `BaseSystem.Update`

**`mod/server/component/dimensionCompServer.py`**（2）
- `DimensionCompServer.RegisterEntityAOIEvent`
- `DimensionCompServer.UnRegisterEntityAOIEvent`

**`mod/server/component/gameCompServer.py`**（2）
- `GameComponentServer.CloseMobHitBlockDetection`
- `GameComponentServer.OpenMobHitBlockDetection`

**`mod/server/extraMasterApi.py`**（2）
- `GetSystem`
- `RegisterSystem`

**`mod/server/extraServiceApi.py`**（2）
- `GetSystem`
- `RegisterSystem`

**`service/netgameApi.py`**（2）
- `StartRecordEvent`
- `StopRecordEvent`

**`apolloCommon/extraMongoPool.py`**（1）
- `Finish`

**`apolloCommon/extraMysqlPool.py`**（1）
- `Finish`

**`apolloCommon/extraRedisPool.py`**（1）
- `Finish`

**`apolloCommon/mongoPool.py`**（1）
- `Finish`

**`apolloCommon/mysqlPool.py`**（1）
- `Finish`

**`apolloCommon/redisPool.py`**（1）
- `Finish`

**`apolloCommon/workerPool.py`**（1）
- `MainPool.Finish`

**`mod/client/component/frameAniSkeletonBindComp.py`**（1）
- `FrameAniSkeletonBindComp.Bind`

**`mod/client/component/particleSkeletonBindComp.py`**（1）
- `ParticleSkeletonBindComp.Bind`

**`mod/client/plugin/illustratedBook/comp/preset/entityComp.py`**（1）
- `EntityComp.SetDataBeforeShow`

**`mod/client/plugin/illustratedBook/comp/preset/highlightComp.py`**（1）
- `HighlightComp.SetDataBeforeShow`

**`mod/client/plugin/illustratedBook/comp/preset/progressBarComp.py`**（1）
- `ProgressBarComp.SetDataBeforeShow`

**`mod/client/plugin/illustratedBook/comp/preset/tableRecipeComp.py`**（1）
- `TableRecipeComp.SetDataBeforeShow`

**`mod/server/extraServerApi.py`**（1）
- `AddEntityTickEventWhiteList`

</details>
