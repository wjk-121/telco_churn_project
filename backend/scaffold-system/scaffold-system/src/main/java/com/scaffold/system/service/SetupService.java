package com.scaffold.system.service;

import com.scaffold.common.exception.BusinessException;
import com.scaffold.system.domain.dto.SetupSuperAdminRequest;
import com.scaffold.system.domain.vo.SetupResultResponse;
import com.scaffold.system.domain.vo.SetupStatusResponse;
import com.scaffold.system.mapper.SetupMapper;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 出厂初始化门禁业务。
 * 初始化只允许在服务器本机完成。局域网用户能看到状态提示，但永远不能通过
 * 这个接口写入第一个账号，避免把超级管理员密码在网络上暴露出去。
 */
@Service
public class SetupService {

    private static final String LOCAL_MESSAGE = "检测到还没有超级管理员，请设置管理员的姓名、手机号和密码";
    private static final String REMOTE_MESSAGE = "请在服务器主机完成超级管理员初始化";
    private static final String COMPLETED_MESSAGE = "超级管理员已完成初始化，请使用刚设置的手机号和密码登录";

    private final SetupMapper mapper;
    private final PasswordEncoder passwordEncoder;

    public SetupService(SetupMapper mapper, PasswordEncoder passwordEncoder) {
        this.mapper = mapper;
        this.passwordEncoder = passwordEncoder;
    }

    public SetupStatusResponse status(boolean localAllowed) {
        if (mapper.countEnabledSuperAdminRoles() == 0) {
            throw new BusinessException(500, "系统基础角色不完整，暂时不能打开初始化门禁，请联系运维");
        }
        boolean initialized = mapper.countActiveSuperAdmins() > 0;
        if (initialized) {
            return new SetupStatusResponse(false, localAllowed, "超级管理员已经完成初始化");
        }
        return new SetupStatusResponse(true, localAllowed, localAllowed ? LOCAL_MESSAGE : REMOTE_MESSAGE);
    }

    /**
     * 创建唯一超级管理员。
     * 锁的范围只覆盖 setup 配置行和内置角色行，事务中任何异常都会整体回滚，
     * 不会留下只有用户、没有角色的半成品账号。
     */
    @Transactional
    public SetupResultResponse createSuperAdmin(SetupSuperAdminRequest request) {
        String name = required(request == null ? null : request.getName(), "请输入管理员姓名");
        String phone = normalizePhone(request == null ? null : request.getPhone());
        String password = request == null ? null : request.getPassword();
        String confirmPassword = request == null ? null : request.getConfirmPassword();

        validatePhone(phone);
        validatePassword(password, confirmPassword);

        // 兼容已经建好的旧开发库，同时保证首次并发请求在唯一键上排队。
        mapper.insertSetupLockIfMissing();
        Map<String, Object> lockRow = mapper.lockSetupRow();
        if (lockRow == null) {
            throw new BusinessException(500, "系统初始化锁不存在，请先重新执行数据库初始化脚本");
        }
        Long roleId = mapper.lockSuperAdminRole();
        if (roleId == null) {
            throw new BusinessException(500, "系统基础角色不完整，暂时不能初始化超级管理员");
        }
        if (mapper.countActiveSuperAdmins() > 0) {
            throw new BusinessException(409, "超级管理员已经完成初始化，请直接登录");
        }
        if (mapper.countActiveUsername(phone) > 0) {
            throw new BusinessException("这个手机号已经被使用，请换一个手机号");
        }

        Map<String, Object> row = new LinkedHashMap<>();
        row.put("username", phone);
        row.put("phone", phone);
        row.put("name", name);
        row.put("password", passwordEncoder.encode(password));
        if (mapper.insertSuperAdmin(row) != 1 || row.get("id") == null) {
            throw new BusinessException(500, "超级管理员创建失败，数据库没有写入完整");
        }
        Long userId = ((Number) row.get("id")).longValue();
        if (mapper.insertSuperAdminRole(userId, roleId) != 1 || mapper.markSetupCompleted(userId) != 1) {
            throw new BusinessException(500, "超级管理员角色绑定失败，初始化已回滚");
        }
        return new SetupResultResponse(userId, phone, COMPLETED_MESSAGE);
    }

    private String required(String value, String message) {
        if (value == null || value.trim().isEmpty()) throw new BusinessException(message);
        String result = value.trim();
        if (result.length() > 64) throw new BusinessException("管理员姓名不能超过 64 个字符");
        return result;
    }

    /** 手机号允许用户输入空格或短横线，数据库统一保存纯数字，便于唯一识别。 */
    private String normalizePhone(String value) {
        if (value == null) throw new BusinessException("请输入管理员手机号");
        return value.replaceAll("[\\s-]", "");
    }

    private void validatePhone(String phone) {
        if (!phone.matches("1[3-9]\\d{9}")) {
            throw new BusinessException("请输入有效的中国大陆手机号（11 位数字）");
        }
    }

    private void validatePassword(String password, String confirmPassword) {
        if (password == null || password.isEmpty()) throw new BusinessException("请输入管理员密码");
        int length = password.codePointCount(0, password.length());
        if (length < 8 || length > 16) throw new BusinessException("密码长度需要为 8–16 个字符");
        if (confirmPassword == null || !password.equals(confirmPassword)) {
            throw new BusinessException("两次输入的密码不一致");
        }
    }
}
