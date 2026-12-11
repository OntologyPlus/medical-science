import { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { App, Form, Input, Button } from 'antd';
import { isAxiosError } from 'axios';
import { UserOutlined, LockOutlined, MedicineBoxOutlined } from '@ant-design/icons';
import { apiClient } from '../api/client';


interface LoginForm {
  username: string;
  password: string;
}

function LoginPage() {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: Location })?.from?.pathname || '/dashboard';

  const onFinish = async (values: LoginForm) => {
    setLoading(true);
    try {
      const res = await apiClient.post('/api/auth/login', values);
      const data = res.data;

      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('refresh_token', data.refresh_token);
      localStorage.setItem('user', JSON.stringify(data.user));

      message.success('登录成功');
      navigate(from, { replace: true });
    } catch (e: unknown) {
      const detail = isAxiosError<{ detail?: string }>(e) ? e.response?.data?.detail : undefined;
      message.error(detail || (e instanceof Error ? e.message : '') || '登录失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="aikg-login">
      <section className="aikg-login-story">
        <div className="aikg-brand"><span className="aikg-brand-mark"><MedicineBoxOutlined /></span><span><strong>AI 医学平台</strong><small>MEDICAL SCIENCE</small></span></div>
        <h1>连接医学知识<br />专注每一步研究</h1>
        <p>将研究资料、医学监察、文档撰写与竞品情报汇聚到同一个工作空间。</p>
        <div className="aikg-login-topics"><span>医学知识</span><span>临床监察</span><span>研究洞察</span></div>
      </section>
      <section className="aikg-login-form">
        <div className="aikg-login-form-inner">
          <h2>欢迎回来</h2>
          <p>登录您的账户，继续医学研究工作。</p>
          <Form<LoginForm> name="login" layout="vertical" onFinish={onFinish} size="large">
            <Form.Item name="username" label="用户名" rules={[{ required: true, message: '请输入用户名' }]}>
              <Input prefix={<UserOutlined />} placeholder="请输入用户名" autoComplete="username" />
            </Form.Item>
            <Form.Item name="password" label="密码" rules={[{ required: true, message: '请输入密码' }]}>
              <Input.Password prefix={<LockOutlined />} placeholder="请输入密码" autoComplete="current-password" />
            </Form.Item>
            <Form.Item className="mt-7!">
              <Button type="primary" htmlType="submit" loading={loading} block>登录工作空间</Button>
            </Form.Item>
          </Form>
          <span className="aikg-login-footnote">医学科学组数字化工作台</span>
        </div>
      </section>
    </div>
  );
}

export default LoginPage;
