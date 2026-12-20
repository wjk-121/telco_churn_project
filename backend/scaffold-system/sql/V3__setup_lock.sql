-- 首次超级管理员初始化的并发锁记录。
-- config_value 为空表示门禁未完成，写入用户 ID 后表示已完成。
INSERT IGNORE INTO sys_config
    (config_name, config_key, config_value, config_type, builtin, remark, create_by, update_by)
VALUES
    ('系统初始化-超级管理员锁', 'system.superAdminId', '', 'N', 1,
     '仅用于首次超级管理员初始化的并发锁，不在普通配置页面修改', 'system', 'system');
