# RDFZ Sandbox 前端 API 协议文档

更新时间：2025年9月26日

## 基础配置

### 服务器地址
- 开发环境：`http://36.111.150.146:8888/rdfz-md-server`
- 生产环境：根据实际部署调整

### 通用响应格式
```json
{
  "code": 0,        // 0表示成功，非0表示错误
  "message": "OK",  // 响应消息
  "data": {}        // 响应数据
}
```

### 认证方式
- 使用 JWT Bearer Token
- Header: `Authorization: Bearer {accessToken}`

## 1. 用户认证接口

### 1.1 用户注册
**接口**: `POST /auth/register`

**请求参数**:
```json
{
  "username": "test1",
  "email": "test1@example.com",
  "password": "test1",
  "grade": "test1",
  "className": "test1",
  "nickname": "test1",
  "minecraftId": "test1"
}
```

**成功响应**:
```json
{
  "code": 0,
  "message": "OK",
  "data": {
    "accessToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "tokenType": "bearer",
    "refreshToken": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "user": {
      "id": "3e81a13f-6930-4e04-bd11-cff3856ade4b",
      "username": "test1",
      "email": "test1@example.com",
      "nickname": "test1",
      "grade": "test1",
      "className": "test1",
      "minecraftId": "test1",
      "avatar": null,
      "bio": null,
      "role": "member",
      "isVerified": false,
      "createdAt": "2025-09-24T14:53:49.934608",
      "updatedAt": "2025-09-24T14:53:49.934614",
      "lastLoginAt": null
    }
  }
}
```
### 1.2 用户登录
**接口**: `POST /auth/login`

**请求参数**:
```json
{
  "email": "user@example.com",
  "password": "123456"
}
```

**失败响应**:
```json
{
  "code": 401,
  "message": "Invalid credentials",
  "data": {
    "traceId": "faa2ebe9-de7b-49a5-a1c5-7d9b76414ce7"
  }
}
```

**成功响应**:
```json
{
  "code": 0,
  "message": "OK",
  "data": {
    "accessToken": "string",
    "tokenType": "bearer",
    "refreshToken": "string",
    "user": {
      "id": "string",
      "username": "string",
      "email": "user@example.com",
      "nickname": "string",
      "grade": "string",
      "className": "string",
      "minecraftId": "string",
      "avatar": "string",
      "bio": "string",
      "role": "string",
      "isVerified": false,
      "createdAt": "2025-09-26T12:16:16.027Z",
      "updatedAt": "2025-09-26T12:16:16.027Z",
      "lastLoginAt": "2025-09-26T12:16:16.027Z"
    }
  }
}
```

## 2. 用户管理接口

### 2.1 获取用户列表
**接口**: `GET /users?page=1&limit=10`

**请求头**:
```
Authorization: Bearer {accessToken}
```

**请求参数**:
- `page`: 页码（可选，默认1）
- `limit`: 每页数量（可选，默认10）

  {
  "code": 0,
  "message": "OK",
  "data": {
    "items": [
      {
        "id": "4b235dab-751a-4b41-994f-22b460bb43ed",
        "username": "testuser",
        "email": "test@example.com",
        "nickname": null,
        "grade": "高一",
        "className": "1班",
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-19T15:29:27.071701",
        "updatedAt": "2025-09-19T15:29:39.834568",
        "lastLoginAt": "2025-09-19T15:29:39.832774"
      },
      {
        "id": "b76bffab-8d8f-4bf2-b295-2f562908a2aa",
        "username": "panjy",
        "email": "panjy@qq.com",
        "nickname": null,
        "grade": "初一",
        "className": "1 班",
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-19T15:37:40.776937",
        "updatedAt": "2025-09-19T23:29:20.031224",
        "lastLoginAt": "2025-09-19T23:29:20.029448"
      },
      {
        "id": "3e3be678-274f-418b-801d-bee26d44f055",
        "username": "panzj",
        "email": "598432467@qq.com",
        "nickname": null,
        "grade": "初二",
        "className": "8",
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T00:14:25.000433",
        "updatedAt": "2025-09-20T00:14:25.000440",
        "lastLoginAt": null
      },
      {
        "id": "0316488c-1170-4554-8eee-5937c4e829dd",
        "username": "admin",
        "email": "admin@example.com",
        "nickname": "超级管理员",
        "grade": null,
        "className": null,
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "admin",
        "isVerified": true,
        "createdAt": "2025-09-20T00:28:18.397661",
        "updatedAt": "2025-09-26T12:15:58.501655",
        "lastLoginAt": "2025-09-26T12:15:58.498996"
      },
      {
        "id": "21c53a0f-b430-4faf-8e37-a223297f4f26",
        "username": "string",
        "email": "user@example.com",
        "nickname": "string",
        "grade": "string",
        "className": "string",
        "minecraftId": "string",
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T11:53:29.705058",
        "updatedAt": "2025-09-25T14:47:44.179251",
        "lastLoginAt": "2025-09-25T14:47:44.175140"
      },
      {
        "id": "190d5b06-0dca-49e4-9cf7-835056887b90",
        "username": "panzj1",
        "email": "panzj1@example.com",
        "nickname": "string",
        "grade": "string",
        "className": "string",
        "minecraftId": "1",
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T12:04:09.075041",
        "updatedAt": "2025-09-20T12:04:09.075050",
        "lastLoginAt": null
      },
      {
        "id": "d8fe8cb3-50f8-4b06-bdde-c32c59b99932",
        "username": "panzj11",
        "email": "panzj11@example.com",
        "nickname": "string",
        "grade": "string",
        "className": "string",
        "minecraftId": "1",
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T12:04:37.814495",
        "updatedAt": "2025-09-20T12:04:37.814523",
        "lastLoginAt": null
      },
      {
        "id": "d0614249-9ba0-4abe-b506-2c2f251b3b85",
        "username": "panzj111",
        "email": "panzj111@example.com",
        "nickname": "string",
        "grade": "string",
        "className": "string",
        "minecraftId": "1",
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T12:06:43.261839",
        "updatedAt": "2025-09-20T12:09:30.557232",
        "lastLoginAt": "2025-09-20T12:09:30.554900"
      },
      {
        "id": "af1953af-21c0-47dc-beb2-f0f633214220",
        "username": "u1",
        "email": "u1@example.com",
        "nickname": null,
        "grade": null,
        "className": null,
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T12:36:22.213379",
        "updatedAt": "2025-09-20T12:39:03.376505",
        "lastLoginAt": "2025-09-20T12:39:03.329551"
      },
      {
        "id": "3d312af2-9ddb-4df0-9a79-1b58470a8934",
        "username": "u_test1",
        "email": "u_test1@example.com",
        "nickname": null,
        "grade": null,
        "className": null,
        "minecraftId": null,
        "avatar": null,
        "bio": null,
        "role": "member",
        "isVerified": false,
        "createdAt": "2025-09-20T12:49:26.961989",
        "updatedAt": "2025-09-20T12:49:26.961995",
        "lastLoginAt": null
      }
    ],
    "pagination": {
      "page": 1,
      "limit": 10,
      "total": 33,
      "totalPages": 4
    }
  }
}


获取用户信息

curl -X 'GET' \
  'http://36.111.150.146:8888/rdfz-md-server/users/b76bffab-8d8f-4bf2-b295-2f562908a2aa' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwMzE2NDg4Yy0xMTcwLTQ1NTQtOGVlZS01OTM3YzRlODI5ZGQiLCJleHAiOjE3NTg4OTYxNTgsImp0aSI6IjU4ZDFhMjQxMjVlZDQ4YzZiOTBjOTM4MGJhMjAzZDUzIn0.JxvgFIfsCElX5s8AIbqz7P1BtKm-6CcTHShNwjpS0zc'

  {
  "code": 0,
  "message": "OK",
  "data": {
    "id": "b76bffab-8d8f-4bf2-b295-2f562908a2aa",
    "username": "panjy",
    "email": "panjy@qq.com",
    "nickname": null,
    "grade": "初一",
    "className": "1 班",
    "minecraftId": null,
    "avatar": null,
    "bio": null,
    "role": "member",
    "isVerified": false,
    "createdAt": "2025-09-19T15:37:40.776937",
    "updatedAt": "2025-09-19T23:29:20.031224",
    "lastLoginAt": "2025-09-19T23:29:20.029448"
  }
}


更新用户信息
curl -X 'PUT' \
  'http://36.111.150.146:8888/rdfz-md-server/users/b76bffab-8d8f-4bf2-b295-2f562908a2aa' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwMzE2NDg4Yy0xMTcwLTQ1NTQtOGVlZS01OTM3YzRlODI5ZGQiLCJleHAiOjE3NTg4OTYxNTgsImp0aSI6IjU4ZDFhMjQxMjVlZDQ4YzZiOTBjOTM4MGJhMjAzZDUzIn0.JxvgFIfsCElX5s8AIbqz7P1BtKm-6CcTHShNwjpS0zc' \
  -H 'Content-Type: application/json' \
  -d '{
  "username": "panjy",
  "email": "panjy@qq.com",
  "nickname": "pp",
  "grade": "string",
  "className": "string",
  "minecraftId": "string",
  "avatar": "string",
  "bio": "string"
}

成功
 {
  "code": 0,
  "message": "OK",
  "data": {
    "id": "b76bffab-8d8f-4bf2-b295-2f562908a2aa",
    "username": "panjy",
    "email": "panjy@qq.com",
    "nickname": "pp",
    "grade": "string",
    "className": "string",
    "minecraftId": "string",
    "avatar": "string",
    "bio": "string",
    "role": "member",
    "isVerified": false,
    "createdAt": "2025-09-19T15:37:40.776937",
    "updatedAt": "2025-09-26T12:21:08.891296",
    "lastLoginAt": "2025-09-19T23:29:20.029448"
  }
}


当前用户信息
curl -X 'GET' \
  'http://36.111.150.146:8888/rdfz-md-server/users/me' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwMzE2NDg4Yy0xMTcwLTQ1NTQtOGVlZS01OTM3YzRlODI5ZGQiLCJleHAiOjE3NTg4OTYxNTgsImp0aSI6IjU4ZDFhMjQxMjVlZDQ4YzZiOTBjOTM4MGJhMjAzZDUzIn0.JxvgFIfsCElX5s8AIbqz7P1BtKm-6CcTHShNwjpS0zc'

  {
  "code": 0,
  "message": "OK",
  "data": {
    "id": "string",
    "username": "string",
    "email": "user@example.com",
    "nickname": "string",
    "grade": "string",
    "className": "string",
    "minecraftId": "string",
    "avatar": "string",
    "bio": "string",
    "role": "string",
    "isVerified": false,
    "createdAt": "2025-09-26T12:22:02.249Z",
    "updatedAt": "2025-09-26T12:22:02.249Z",
    "lastLoginAt": "2025-09-26T12:22:02.249Z"
  }
}

更新密码
curl -X 'PUT' \
  'http://36.111.150.146:8888/rdfz-md-server/users/me/password' \
  -H 'accept: application/json' \
  -H 'Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIwMzE2NDg4Yy0xMTcwLTQ1NTQtOGVlZS01OTM3YzRlODI5ZGQiLCJleHAiOjE3NTg4OTYxNTgsImp0aSI6IjU4ZDFhMjQxMjVlZDQ4YzZiOTBjOTM4MGJhMjAzZDUzIn0.JxvgFIfsCElX5s8AIbqz7P1BtKm-6CcTHShNwjpS0zc' \
  -H 'Content-Type: application/json' \
  -d '{
  "currentPassword": "12345678",
  "newPassword": "12345679"
}'

{
  "code": 0,
  "message": "OK",
  "data": null
}