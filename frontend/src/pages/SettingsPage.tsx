import PageHeader from '../components/PageHeader';
import { useEffect, useState } from 'react';
import { App,
  Card,
  Typography,
  Switch,
  Form,
  Input,
  Button,
  Tabs,
  Divider,
  Modal,
  Spin } from 'antd';
import { Link } from 'react-router-dom';
import {
  MoonOutlined,
  SunOutlined,
  UserOutlined,
  BellOutlined,
  SecurityScanOutlined,
  DatabaseOutlined,
} from '@ant-design/icons';
import { useTheme } from '../theme/themeContext';
import { apiClient } from '../api/client';

const { Title, Paragraph, Text } = Typography;

function SettingsPage() {
  const { message } = App.useApp();
  const { themeMode, toggleTheme } = useTheme();
  const [form] = Form.useForm();
  const [pwdForm] = Form.useForm();
  const [userId, setUserId] = useState<string | null>(null);
  const [profileLoading, setProfileLoading] = useState(true);
  const [savingProfile, setSavingProfile] = useState(false);
  const [pwdModalOpen, setPwdModalOpen] = useState(false);
  const [changingPwd, setChangingPwd] = useState(false);

  useEffect(() => {
    (async () => {
      const token = localStorage.getItem('access_token');
      if (!token) {
        setProfileLoading(false);
        return;
      }
      try {
        const res = await apiClient.get('/api/auth/me');
        const user = res.data;
        setUserId(user.id);
        form.setFieldsValue({
          name: user.name || user.display_name || '',
          email: user.email || '',
          organization: user.organization || '',
        });
      } catch {
        message.error('获取用户信息失败');
      } finally {
        setProfileLoading(false);
      }
    })();
  }, [form, message]);

  const handleSaveProfile = async (values: { name: string; email: string; organization?: string }) => {
    if (!userId) {
      message.error('用户信息未加载');
      return;
    }
    setSavingProfile(true);
    try {
      await apiClient.put('/api/auth/users/' + userId, values);
      message.success('个人资料已保存');
    } catch {
      message.error('保存失败，请重试');
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (values: { old_password: string; new_password: string }) => {
    setChangingPwd(true);
    try {
      await apiClient.post('/api/auth/change-password', {
        old_password: values.old_password,
        new_password: values.new_password,
      });
      message.success('密码修改成功');
      setPwdModalOpen(false);
      pwdForm.resetFields();
    } catch {
      message.error('密码修改失败，请检查当前密码是否正确');
    } finally {
      setChangingPwd(false);
    }
  };

  const items = [
    {
      key: 'appearance',
      label: (
        <span>
          <SunOutlined className="mr-2!" />
          外观
        </span>
      ),
      children: (
        <div className="[max-width:600px]!">
          <Card className="aikg-card">
            <Title level={5} className="mb-4!">主题设置</Title>
            <Form layout="vertical">
              <Form.Item label="深色模式">
                <Switch
                  checked={themeMode === 'dark'}
                  onChange={toggleTheme}
                  checkedChildren={<MoonOutlined />}
                  unCheckedChildren={<SunOutlined />}
                />
                <Text type="secondary" className="ml-3! text-sm!">
                  {themeMode === 'dark' ? '当前为深色模式' : '当前为浅色模式'}
                </Text>
              </Form.Item>
              <Divider />
              <Form.Item label="界面语言">
                <Text>简体中文</Text>
              </Form.Item>
            </Form>
          </Card>
        </div>
      ),
    },
    {
      key: 'profile',
      label: (
        <span>
          <UserOutlined className="mr-2!" />
          个人资料
        </span>
      ),
      children: (
        <div className="[max-width:600px]!">
          <Card className="aikg-card">
            <Title level={5} className="mb-4!">个人信息</Title>
            <Spin spinning={profileLoading}>
            <Form
              form={form}
              layout="vertical"
              onFinish={handleSaveProfile}
            >
              <Form.Item
                name="name"
                label="姓名"
                rules={[{ required: true, message: '请输入姓名' }]}
              >
                <Input placeholder="请输入姓名" />
              </Form.Item>
              <Form.Item
                name="email"
                label="邮箱"
                rules={[
                  { required: true, message: '请输入邮箱' },
                  { type: 'email', message: '请输入有效的邮箱地址' },
                ]}
              >
                <Input placeholder="请输入邮箱" />
              </Form.Item>
              <Form.Item name="organization" label="所属组织">
                <Input placeholder="请输入组织名称" />
              </Form.Item>
              <Form.Item>
                <Button type="primary" htmlType="submit" loading={savingProfile}>
                  保存更改
                </Button>
              </Form.Item>
            </Form>
            </Spin>
          </Card>
        </div>
      ),
    },
    {
      key: 'notifications',
      label: (
        <span>
          <BellOutlined className="mr-2!" />
          通知
        </span>
      ),
      children: (
        <div className="[max-width:600px]!">
          <Card className="aikg-card">
            <Title level={5} className="mb-4!">通知设置</Title>
            <Form layout="vertical">
              <Form.Item label="邮件通知">
                <Switch defaultChecked />
                <Text type="secondary" className="ml-3! text-sm!">
                  接收重要操作的邮件通知
                </Text>
              </Form.Item>
              <Divider className="[margin:12px_0]!" />
              <Form.Item label="研究状态变更">
                <Switch defaultChecked />
                <Text type="secondary" className="ml-3! text-sm!">
                  临床研究状态变更时通知
                </Text>
              </Form.Item>
              <Divider className="[margin:12px_0]!" />
              <Form.Item label="文档处理完成">
                <Switch defaultChecked />
                <Text type="secondary" className="ml-3! text-sm!">
                  文档解析或 Wiki 处理完成时通知
                </Text>
              </Form.Item>
            </Form>
          </Card>
        </div>
      ),
    },
    {
      key: 'registry',
      label: (
        <span>
          <DatabaseOutlined className="mr-2!" />
          数据登记
        </span>
      ),
      children: (
        <div className="[max-width:600px]!">
          <Card className="aikg-card">
            <Title level={5} className="mb-2!">非本组需求（数据登记）</Title>
            <Paragraph type="secondary" className="mb-4!">
              《医学科学组需求》范围为监察、撰写、竞品、知识库。研发与实验室入口暂隐，API 与路由保留；质量管理仍可从下方进入。
            </Paragraph>
            <ul className="[padding-left:18px]! mb-6!">
              <li><Link to="/quality">质量管理 (QMS)</Link></li>
            </ul>
            <Title level={5} className="mb-2!">知识库相关</Title>
            <Paragraph type="secondary" className="mb-4!">
              文献精读属于需求 2.4.4，入口也可从知识库笔记本进入。
            </Paragraph>
            <ul className="[padding-left:18px]! mb-0!">
              <li><Link to="/literature">文献阅读</Link></li>
            </ul>
          </Card>
        </div>
      ),
    },
    {
      key: 'security',
      label: (
        <span>
          <SecurityScanOutlined className="mr-2!" />
          安全
        </span>
      ),
      children: (
        <div className="[max-width:600px]!">
          <Card className="aikg-card">
            <Title level={5} className="mb-4!">安全设置</Title>
            <Form layout="vertical">
              <Form.Item label="修改密码">
                <Button onClick={() => setPwdModalOpen(true)}>修改密码</Button>
              </Form.Item>
              <Divider className="[margin:12px_0]!" />
              <Form.Item label="API 密钥">
                <Text type="secondary">管理用于 API 访问的密钥</Text>
                <div className="mt-2!">
                  <Button type="primary">生成新密钥</Button>
                </div>
              </Form.Item>
            </Form>
          </Card>
        </div>
      ),
    },
  ];

  return (
    <div className="aikg-page-shell">
      <div className="aikg-page-inner">
        <PageHeader title="设置" eyebrow="工作空间" description="管理个人信息、外观偏好与账户安全。" />

        <Tabs
          defaultActiveKey="appearance"
          items={items}
          size="large"
          className="[max-width:700px]!"
        />

        <Modal
          title="修改密码"
          open={pwdModalOpen}
          onCancel={() => { setPwdModalOpen(false); pwdForm.resetFields(); }}
          footer={null}
        >
          <Form
            form={pwdForm}
            layout="vertical"
            onFinish={handleChangePassword}
          >
            <Form.Item
              name="old_password"
              label="当前密码"
              rules={[{ required: true, message: '请输入当前密码' }]}
            >
              <Input.Password placeholder="请输入当前密码" />
            </Form.Item>
            <Form.Item
              name="new_password"
              label="新密码"
              rules={[{ required: true, message: '请输入新密码' }, { min: 6, message: '密码至少6个字符' }]}
            >
              <Input.Password placeholder="请输入新密码" />
            </Form.Item>
            <Form.Item
              name="confirm_password"
              label="确认新密码"
              dependencies={['new_password']}
              rules={[
                { required: true, message: '请确认新密码' },
                ({ getFieldValue }) => ({
                  validator(_, value) {
                    if (!value || getFieldValue('new_password') === value) {
                      return Promise.resolve();
                    }
                    return Promise.reject(new Error('两次输入的密码不一致'));
                  },
                }),
              ]}
            >
              <Input.Password placeholder="请再次输入新密码" />
            </Form.Item>
            <Form.Item>
              <Button type="primary" htmlType="submit" loading={changingPwd}>
                确认修改
              </Button>
            </Form.Item>
          </Form>
        </Modal>
      </div>
    </div>
  );
}

export default SettingsPage;
