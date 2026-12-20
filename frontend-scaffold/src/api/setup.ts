import type { HttpClient } from './http'

/** 首次启动门禁状态。localAllowed 只代表当前浏览器是否在服务器本机。 */
export interface SetupStatusResponse {
  needsInitialization: boolean
  localAllowed: boolean
  message: string
}

/** 创建完成后只返回账号识别信息，不把密码或数据库凭据回传到页面。 */
export interface SetupResultResponse {
  userId: number
  username: string
  message: string
}

export interface SetupSuperAdminRequest {
  name: string
  phone: string
  password: string
  confirmPassword: string
}

export function createSetupApi(client: HttpClient) {
  return {
    status: () => client.get<SetupStatusResponse>('/setup/status'),
    createSuperAdmin: (body: SetupSuperAdminRequest) => client.post<SetupResultResponse>('/setup/super-admin', body),
  }
}
