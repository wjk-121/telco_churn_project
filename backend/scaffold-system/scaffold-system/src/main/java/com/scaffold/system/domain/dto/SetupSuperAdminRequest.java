package com.scaffold.system.domain.dto;

/**
 * 首次安装时由服务器主机提交的超级管理员信息。
 * 这里故意只保留初始化需要的四个字段，不复用普通用户新增 DTO，避免把
 * 部门、岗位等后台字段误带进出厂门禁。
 */
public class SetupSuperAdminRequest {

    private String name;
    private String phone;
    private String password;
    private String confirmPassword;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getPhone() { return phone; }
    public void setPhone(String phone) { this.phone = phone; }
    public String getPassword() { return password; }
    public void setPassword(String password) { this.password = password; }
    public String getConfirmPassword() { return confirmPassword; }
    public void setConfirmPassword(String confirmPassword) { this.confirmPassword = confirmPassword; }
}
