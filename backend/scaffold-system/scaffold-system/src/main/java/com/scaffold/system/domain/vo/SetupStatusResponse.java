package com.scaffold.system.domain.vo;

/** 首次启动门禁的状态，局域网请求只拿到提示，不拿到可提交权限。 */
public record SetupStatusResponse(boolean needsInitialization, boolean localAllowed, String message) {
}
