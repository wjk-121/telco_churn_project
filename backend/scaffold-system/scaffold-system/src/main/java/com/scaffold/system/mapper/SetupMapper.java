package com.scaffold.system.mapper;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.Map;

/**
 * 初始化门禁专用 SQL。
 * 超级管理员角色行和 setup 锁配置行都会在事务中锁住，两个同时点击提交的
 * 本机请求会排队复查，后一个请求不会再创建第二个超级管理员。
 */
@Mapper
public interface SetupMapper {

    String SETUP_LOCK_KEY = "system.superAdminId";

    /** 兼容旧开发库或手工导入数据库，缺少锁配置时先补一行。 */
    @Insert("""
            INSERT IGNORE INTO sys_config
                (config_name, config_key, config_value, config_type, builtin, remark, create_by, update_by)
            VALUES
                ('系统初始化-超级管理员锁', 'system.superAdminId', '', 'N', 1,
                 '仅用于首次超级管理员初始化的并发锁，不在普通配置页面修改', 'system', 'system')
            """)
    void insertSetupLockIfMissing();

    /** 锁定唯一的初始化记录，事务结束前其他初始化提交会等待。 */
    @Select("SELECT id, config_value AS value FROM sys_config WHERE config_key = 'system.superAdminId' FOR UPDATE")
    Map<String, Object> lockSetupRow();

    /** 同时锁定内置超级管理员角色，确保基础角色被删除或停用时能明确报错。 */
    @Select("""
            SELECT id
            FROM sys_role
            WHERE role_code = 'super_admin' AND deleted = 0 AND status = 1
            LIMIT 1
            FOR UPDATE
            """)
    Long lockSuperAdminRole();

    /** 状态页先确认脚手架基础角色仍然存在，坏库不会误显示可填写门禁。 */
    @Select("""
            SELECT COUNT(*)
            FROM sys_role
            WHERE role_code = 'super_admin' AND deleted = 0 AND status = 1
            """)
    long countEnabledSuperAdminRoles();

    /** 只统计有效账号，已软删除账号不会挡住重新初始化。 */
    @Select("""
            SELECT COUNT(*)
            FROM sys_user u
            JOIN sys_user_role ur ON ur.user_id = u.id
            JOIN sys_role r ON r.id = ur.role_id
            WHERE r.role_code = 'super_admin'
              AND r.deleted = 0 AND r.status = 1
              AND u.deleted = 0 AND u.status = 1
            """)
    long countActiveSuperAdmins();

    @Select("""
            SELECT COUNT(*)
            FROM sys_user
            WHERE username = #{username} AND deleted = 0
            """)
    long countActiveUsername(@Param("username") String username);

    @Insert("""
            INSERT INTO sys_user
                (username, password, nickname, phone, status, deleted, create_by, update_by)
            VALUES
                (#{row.username}, #{row.password}, #{row.name}, #{row.phone}, 1, 0, 'system', 'system')
            """)
    @Options(useGeneratedKeys = true, keyProperty = "row.id")
    int insertSuperAdmin(@Param("row") Map<String, Object> row);

    @Insert("INSERT INTO sys_user_role (user_id, role_id) VALUES (#{userId}, #{roleId})")
    int insertSuperAdminRole(@Param("userId") Long userId, @Param("roleId") Long roleId);

    /** 写入账号 ID，便于运维在数据库里确认初始化已经完成。 */
    @org.apache.ibatis.annotations.Update("""
            UPDATE sys_config
            SET config_value = #{userId}, update_by = 'system', update_time = NOW()
            WHERE config_key = 'system.superAdminId'
            """)
    int markSetupCompleted(@Param("userId") Long userId);
}
