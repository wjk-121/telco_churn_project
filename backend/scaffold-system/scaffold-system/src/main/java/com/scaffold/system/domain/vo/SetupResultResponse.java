package com.scaffold.system.domain.vo;

/** 创建超级管理员后的安全回执，不返回密码或数据库敏感信息。 */
public record SetupResultResponse(Long userId, String username, String message) {
}
