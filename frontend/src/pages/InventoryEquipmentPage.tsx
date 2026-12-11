import PageHeader from '../components/PageHeader';
import { useState, useEffect, useCallback } from 'react';
import type { Dayjs } from 'dayjs';
import { App,
  Card,
  Row,
  Col,
  Statistic,
  Tabs,
  Table,
  Button,
  Modal,
  Form,
  Input,
  Select,
  DatePicker,
  Tag,
  Spin } from 'antd';
import {
  PlusOutlined,
  InboxOutlined,
  WarningOutlined,
  ClockCircleOutlined,
  ShoppingCartOutlined,
  } from '@ant-design/icons';
import * as inventoryApi from '../api/inventory';
import * as equipmentApi from '../api/equipment';
import type {
  Material,
  MaterialLot,
  PurchaseRequest,
  InventoryDashboard,
} from '../api/inventory';
import type {
  Equipment,
  EquipmentReservation,
} from '../api/equipment';
import FrozenRegistryBanner from '../components/FrozenRegistryBanner';

const { Option } = Select;

interface ReservationFormValues {
  equipment_id?: number;
  title?: string;
  reserved_by?: string;
  start_time?: Dayjs;
  end_time?: Dayjs;
  purpose?: string;
}

// Material status colors
const materialStatusColors: Record<string, string> = {
  in_stock: 'green',
  low_stock: 'orange',
  out_of_stock: 'red',
  expired: 'default',
};
const materialStatusLabels: Record<string, string> = {
  in_stock: '库存充足',
  low_stock: '库存不足',
  out_of_stock: '缺货',
  expired: '已过期',
};

// Material type labels
const materialTypeLabels: Record<string, string> = {
  raw_material: '原料',
  excipient: '辅料',
  packaging: '包材',
  reagent: '试剂',
  consumable: '耗材',
  reference_standard: '对照品',
  other: '其他',
};

// Purchase request status colors
const purchaseStatusColors: Record<string, string> = {
  requested: 'blue',
  approved: 'green',
  ordered: 'orange',
  received: 'gold',
  cancelled: 'default',
};
const purchaseStatusLabels: Record<string, string> = {
  requested: '已申请',
  approved: '已批准',
  ordered: '已下单',
  received: '已收货',
  cancelled: '已取消',
};

// Equipment status colors
const equipmentStatusColors: Record<string, string> = {
  active: 'green',
  under_maintenance: 'orange',
  out_of_service: 'red',
  retired: 'default',
};
const equipmentStatusLabels: Record<string, string> = {
  active: '正常',
  under_maintenance: '维护中',
  out_of_service: '停用',
  retired: '已报废',
};

// Calibration status colors
const calibrationStatusColors: Record<string, string> = {
  current: 'green',
  due_soon: 'orange',
  overdue: 'red',
};
const calibrationStatusLabels: Record<string, string> = {
  current: '合格',
  due_soon: '即将到期',
  overdue: '已过期',
};

// Equipment category labels
const equipmentCategoryLabels: Record<string, string> = {
  analytical: '分析仪器',
  production: '生产设备',
  packaging: '包装设备',
  hvac: 'HVAC',
  utility: '公用设备',
  laboratory: '实验室设备',
  other: '其他',
};

const InventoryEquipmentPage: React.FC = () => {
  const { message } = App.useApp();
  const [loading, setLoading] = useState(true);
  const [invDashboard, setInvDashboard] = useState<InventoryDashboard | null>(null);
  const [activeTab, setActiveTab] = useState('inv_dashboard');

  // Materials
  const [materials, setMaterials] = useState<Material[]>([]);
  const [materialsLoading, setMaterialsLoading] = useState(false);
  const [materialModalVisible, setMaterialModalVisible] = useState(false);
  const [materialForm] = Form.useForm();
  const [selectedMaterialId, setSelectedMaterialId] = useState<number | null>(null);
  const [lots, setLots] = useState<MaterialLot[]>([]);
  const [lotsLoading, setLotsLoading] = useState(false);

  // Purchase Requests
  const [purchaseRequests, setPurchaseRequests] = useState<PurchaseRequest[]>([]);
  const [purchaseLoading, setPurchaseLoading] = useState(false);

  // Equipment
  const [equipmentList, setEquipmentList] = useState<Equipment[]>([]);
  const [equipmentLoading, setEquipmentLoading] = useState(false);
  const [equipmentModalVisible, setEquipmentModalVisible] = useState(false);
  const [equipmentForm] = Form.useForm();

  // Reservations
  const [reservations, setReservations] = useState<EquipmentReservation[]>([]);
  const [reservationsLoading, setReservationsLoading] = useState(false);
  const [reservationModalVisible, setReservationModalVisible] = useState(false);
  const [reservationForm] = Form.useForm();

  const loadDashboards = useCallback(async () => {
    try {
      const [invData] = await Promise.all([
        inventoryApi.getInventoryDashboard(),
        equipmentApi.getEquipmentDashboard(),
      ]);
      setInvDashboard(invData);
    } catch {
      message.error('加载仪表盘失败');
    } finally {
      setLoading(false);
    }
  }, [message]);

  const loadMaterials = useCallback(async () => {
    setMaterialsLoading(true);
    try {
      const data = await inventoryApi.listMaterials();
      setMaterials(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载物料列表失败');
    } finally {
      setMaterialsLoading(false);
    }
  }, [message]);

  const loadLots = async (materialId: number) => {
    setLotsLoading(true);
    try {
      const data = await inventoryApi.listLots(materialId);
      setLots(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载批次列表失败');
    } finally {
      setLotsLoading(false);
    }
  };

  const loadPurchaseRequests = useCallback(async () => {
    setPurchaseLoading(true);
    try {
      const data = await inventoryApi.listPurchaseRequests();
      setPurchaseRequests(Array.isArray(data) ? data : []);
    } catch {
      message.error('加载采购申请列表失败');
    } finally {
      setPurchaseLoading(false);
    }
  }, [message]);

  const loadEquipment = useCallback(async (): Promise<Equipment[]> => {
    setEquipmentLoading(true);
    try {
      const data = await equipmentApi.listEquipment();
      const list = Array.isArray(data) ? data : [];
      setEquipmentList(list);
      return list;
    } catch {
      message.error('加载设备列表失败');
      return [];
    } finally {
      setEquipmentLoading(false);
    }
  }, [message]);

  const loadReservations = useCallback(async (currentEquipment: Equipment[]) => {
    setReservationsLoading(true);
    try {
      const eqList = currentEquipment.length > 0 ? currentEquipment : await equipmentApi.listEquipment();
      const allReservations: EquipmentReservation[] = [];
      for (const eq of (Array.isArray(eqList) ? eqList : []).slice(0, 20)) {
        try {
          const res = await equipmentApi.listReservations(eq.id);
          if (Array.isArray(res)) allReservations.push(...res);
        } catch {
          // skip failed loads
        }
      }
      setReservations(allReservations);
    } catch {
      message.error('加载预约列表失败');
    } finally {
      setReservationsLoading(false);
    }
  }, [message]);

  useEffect(() => {
    loadDashboards();
  }, [loadDashboards]);

  useEffect(() => {
    if (activeTab === 'materials') loadMaterials();
    else if (activeTab === 'purchases') loadPurchaseRequests();
    else if (activeTab === 'equipment') loadEquipment();
    else if (activeTab === 'reservations') {
      loadEquipment().then((list) => loadReservations(list));
    }
  }, [activeTab, loadMaterials, loadPurchaseRequests, loadEquipment, loadReservations]);

  const handleCreateMaterial = async (values: Record<string, unknown>) => {
    try {
      await inventoryApi.createMaterial({
        ...values,
        current_quantity: Number(values.current_quantity) || 0,
        minimum_quantity: Number(values.minimum_quantity) || 0,
        status: 'in_stock',
      });
      message.success('物料创建成功');
      setMaterialModalVisible(false);
      materialForm.resetFields();
      loadMaterials();
    } catch {
      message.error('创建物料失败');
    }
  };

  const handleCreateEquipment = async (values: Record<string, unknown>) => {
    try {
      await equipmentApi.createEquipment({
        ...values,
        status: 'active',
        calibration_status: 'current',
      });
      message.success('设备创建成功');
      setEquipmentModalVisible(false);
      equipmentForm.resetFields();
      loadEquipment();
    } catch {
      message.error('创建设备失败');
    }
  };

  const handleCreateReservation = async (values: ReservationFormValues) => {
    try {
      const eqId = values.equipment_id;
      if (!eqId) {
        message.error('请选择设备');
        return;
      }
      await equipmentApi.createReservation(eqId, {
        ...values,
        start_time: values.start_time?.format?.('YYYY-MM-DD HH:mm'),
        end_time: values.end_time?.format?.('YYYY-MM-DD HH:mm'),
        status: 'confirmed',
      });
      message.success('预约创建成功');
      setReservationModalVisible(false);
      reservationForm.resetFields();
      loadReservations(equipmentList);
    } catch {
      message.error('创建预约失败');
    }
  };

  // Material columns
  const materialColumns = [
    {
      title: '物料编码',
      dataIndex: 'material_code',
      key: 'material_code',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '类型',
      dataIndex: 'material_type',
      key: 'material_type',
      width: 90,
      render: (val: string) => val ? <Tag>{materialTypeLabels[val] || val}</Tag> : '-',
    },
    {
      title: '规格',
      dataIndex: 'specification',
      key: 'specification',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '当前数量',
      dataIndex: 'current_quantity',
      key: 'current_quantity',
      width: 100,
      render: (val: number) => <span className="font-semibold!">{val}</span>,
    },
    {
      title: '最低数量',
      dataIndex: 'minimum_quantity',
      key: 'minimum_quantity',
      width: 100,
      render: (val: number) => val ?? '-',
    },
    {
      title: '单位',
      dataIndex: 'unit',
      key: 'unit',
      width: 60,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={materialStatusColors[val] || 'default'}>{materialStatusLabels[val] || val}</Tag>
      ),
    },
  ];

  // Lot columns (sub-table)
  const lotColumns = [
    {
      title: '批号',
      dataIndex: 'lot_number',
      key: 'lot_number',
      width: 120,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '供应商',
      dataIndex: 'supplier',
      key: 'supplier',
      width: 120,
      render: (val: string) => val || '-',
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 80,
    },
    {
      title: '剩余数量',
      dataIndex: 'remaining_quantity',
      key: 'remaining_quantity',
      width: 90,
      render: (val: number) => <span className="font-semibold!">{val}</span>,
    },
    {
      title: '接收日期',
      dataIndex: 'received_date',
      key: 'received_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '有效期',
      dataIndex: 'expiry_date',
      key: 'expiry_date',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 80,
      render: (val: string) => <Tag>{val}</Tag>,
    },
  ];

  // Purchase request columns
  const purchaseColumns = [
    {
      title: '申请编号',
      dataIndex: 'request_number',
      key: 'request_number',
      width: 130,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '物料名称',
      dataIndex: 'material_name',
      key: 'material_name',
      width: 140,
      render: (val: string) => val || '-',
    },
    {
      title: '数量',
      dataIndex: 'quantity',
      key: 'quantity',
      width: 80,
    },
    {
      title: '预估费用',
      dataIndex: 'estimated_cost',
      key: 'estimated_cost',
      width: 110,
      render: (val: number) => val != null ? `¥${val.toLocaleString()}` : '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={purchaseStatusColors[val] || 'default'}>{purchaseStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '需求日期',
      dataIndex: 'required_date',
      key: 'required_date',
      width: 110,
      render: (val: string) => val || '-',
    },
  ];

  // Equipment columns
  const equipmentColumns = [
    {
      title: '设备编号',
      dataIndex: 'equipment_id',
      key: 'equipment_id',
      width: 110,
      render: (text: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{text}</span>,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      ellipsis: true,
    },
    {
      title: '类别',
      dataIndex: 'category',
      key: 'category',
      width: 100,
      render: (val: string) => val ? <Tag color="geekblue">{equipmentCategoryLabels[val] || val}</Tag> : '-',
    },
    {
      title: '制造商',
      dataIndex: 'manufacturer',
      key: 'manufacturer',
      width: 110,
      render: (val: string) => val || '-',
    },
    {
      title: '型号',
      dataIndex: 'model',
      key: 'model',
      width: 90,
      render: (val: string) => val || '-',
    },
    {
      title: '位置',
      dataIndex: 'location',
      key: 'location',
      width: 100,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => (
        <Tag color={equipmentStatusColors[val] || 'default'}>{equipmentStatusLabels[val] || val}</Tag>
      ),
    },
    {
      title: '校准状态',
      dataIndex: 'calibration_status',
      key: 'calibration_status',
      width: 100,
      render: (val: string) => val ? (
        <Tag color={calibrationStatusColors[val] || 'default'}>{calibrationStatusLabels[val] || val}</Tag>
      ) : '-',
    },
  ];

  // Reservation columns
  const reservationColumns = [
    {
      title: '设备名称',
      dataIndex: 'equipment_name',
      key: 'equipment_name',
      width: 140,
      render: (val: string) => <span className="[color:var(--aikg-primary)]! [font-weight:500]!">{val || '-'}</span>,
    },
    {
      title: '预约标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
    },
    {
      title: '预约人',
      dataIndex: 'reserved_by',
      key: 'reserved_by',
      width: 100,
      render: (val: string) => val || '-',
    },
    {
      title: '开始时间',
      dataIndex: 'start_time',
      key: 'start_time',
      width: 160,
      render: (val: string) => val || '-',
    },
    {
      title: '结束时间',
      dataIndex: 'end_time',
      key: 'end_time',
      width: 160,
      render: (val: string) => val || '-',
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 90,
      render: (val: string) => {
        const colorMap: Record<string, string> = {
          confirmed: 'green',
          pending: 'blue',
          cancelled: 'default',
          completed: 'gold',
        };
        const labelMap: Record<string, string> = {
          confirmed: '已确认',
          pending: '待确认',
          cancelled: '已取消',
          completed: '已完成',
        };
        return <Tag color={colorMap[val] || 'default'}>{labelMap[val] || val}</Tag>;
      },
    },
  ];

  const tabItems = [
    {
      key: 'inv_dashboard',
      label: 'Inventory Dashboard',
      children: (
        <Spin spinning={loading}>
          <Row gutter={[16, 16]}>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="Total Materials"
                  value={invDashboard?.total_materials ?? 0}
                  prefix={<InboxOutlined />}
                  styles={{ content: { color: 'var(--aikg-primary)', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="Low Stock"
                  value={invDashboard?.low_stock ?? 0}
                  prefix={<WarningOutlined />}
                  styles={{ content: { color: '#fa8c16', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="Expiring Soon"
                  value={invDashboard?.expiring_soon ?? 0}
                  prefix={<ClockCircleOutlined />}
                  styles={{ content: { color: '#ff4d4f', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
            <Col xs={24} sm={12} lg={6}>
              <Card className="aikg-card aikg-card--hover h-full!">
                <Statistic
                  title="Pending Purchases"
                  value={invDashboard?.pending_purchases ?? 0}
                  prefix={<ShoppingCartOutlined />}
                  styles={{ content: { color: '#722ed1', fontSize: 28, fontWeight: 800 } }}
                />
              </Card>
            </Col>
          </Row>
        </Spin>
      ),
    },
    {
      key: 'materials',
      label: 'Materials',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setMaterialModalVisible(true)}>
              New Material
            </Button>
          </div>
          <Spin spinning={materialsLoading}>
            <Table
              dataSource={materials}
              columns={materialColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
              expandable={{
                expandedRowKeys: selectedMaterialId ? [selectedMaterialId] : [],
                onExpand: async (expanded, record) => {
                  if (expanded) {
                    setSelectedMaterialId(record.id);
                    await loadLots(record.id);
                  } else {
                    setSelectedMaterialId(null);
                    setLots([]);
                  }
                },
                expandedRowRender: () => (
                  <Spin spinning={lotsLoading}>
                    <Table
                      dataSource={lots}
                      columns={lotColumns}
                      rowKey="id"
                      pagination={false}
                      size="small"
                    />
                  </Spin>
                ),
              }}
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'purchases',
      label: 'Purchase Requests',
      children: (
        <Spin spinning={purchaseLoading}>
          <Table
            dataSource={purchaseRequests}
            columns={purchaseColumns}
            rowKey="id"
            pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
            size="middle"
          />
        </Spin>
      ),
    },
    {
      key: 'equipment',
      label: 'Equipment',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setEquipmentModalVisible(true)}>
              New Equipment
            </Button>
          </div>
          <Spin spinning={equipmentLoading}>
            <Table
              dataSource={equipmentList}
              columns={equipmentColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
    {
      key: 'reservations',
      label: 'Reservations',
      children: (
        <div>
          <div className="mb-4! flex! justify-end!">
            <Button type="primary" icon={<PlusOutlined />} onClick={() => setReservationModalVisible(true)}>
              New Reservation
            </Button>
          </div>
          <Spin spinning={reservationsLoading}>
            <Table
              dataSource={reservations}
              columns={reservationColumns}
              rowKey="id"
              pagination={{ pageSize: 15, showTotal: (total) => `共 ${total} 条` }}
              size="middle"
            />
          </Spin>
        </div>
      ),
    },
  ];

  return (
    <div className="aikg-page-inner">
      <FrozenRegistryBanner />
      {/* Header */}
      <PageHeader title="物料与设备" description="查询物料库存、设备状态与维护记录。" eyebrow="数据登记" />

      {/* Tabs */}
      <Tabs
        activeKey={activeTab}
        onChange={setActiveTab}
        items={tabItems}
        size="large"
        className="[background:var(--aikg-surface-card)]! [border-radius:8px]! p-4!"
      />

      {/* Create Material Modal */}
      <Modal
        title="New Material"
        open={materialModalVisible}
        onCancel={() => setMaterialModalVisible(false)}
        onOk={() => materialForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={600}
      >
        <Form form={materialForm} layout="vertical" onFinish={handleCreateMaterial}>
          <Form.Item name="material_code" label="物料编码" rules={[{ required: true, message: '请输入物料编码' }]}>
            <Input placeholder="例如：MAT-001" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="请输入物料名称" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="material_type" label="类型">
                <Select placeholder="选择类型">
                  {Object.entries(materialTypeLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="unit" label="单位">
                <Select placeholder="选择单位">
                  <Option value="kg">kg</Option>
                  <Option value="g">g</Option>
                  <Option value="L">L</Option>
                  <Option value="mL">mL</Option>
                  <Option value="个">个</Option>
                  <Option value="瓶">瓶</Option>
                  <Option value="盒">盒</Option>
                </Select>
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="specification" label="规格">
            <Input placeholder="请输入规格" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="current_quantity" label="当前数量" initialValue={0}>
                <Input type="number" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="minimum_quantity" label="最低数量" initialValue={0}>
                <Input type="number" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="storage_location" label="存储位置">
            <Input placeholder="请输入存储位置" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Equipment Modal */}
      <Modal
        title="New Equipment"
        open={equipmentModalVisible}
        onCancel={() => setEquipmentModalVisible(false)}
        onOk={() => equipmentForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={600}
      >
        <Form form={equipmentForm} layout="vertical" onFinish={handleCreateEquipment}>
          <Form.Item name="equipment_id" label="设备编号" rules={[{ required: true, message: '请输入设备编号' }]}>
            <Input placeholder="例如：EQ-001" />
          </Form.Item>
          <Form.Item name="name" label="名称" rules={[{ required: true, message: '请输入名称' }]}>
            <Input placeholder="请输入设备名称" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="category" label="类别">
                <Select placeholder="选择类别">
                  {Object.entries(equipmentCategoryLabels).map(([k, v]) => (
                    <Option key={k} value={k}>{v}</Option>
                  ))}
                </Select>
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="location" label="位置">
                <Input placeholder="请输入位置" />
              </Form.Item>
            </Col>
          </Row>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="manufacturer" label="制造商">
                <Input placeholder="请输入制造商" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="model" label="型号">
                <Input placeholder="请输入型号" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="serial_number" label="序列号">
            <Input placeholder="请输入序列号" />
          </Form.Item>
          <Form.Item name="description" label="描述">
            <Input.TextArea rows={2} placeholder="请输入描述" />
          </Form.Item>
        </Form>
      </Modal>

      {/* Create Reservation Modal */}
      <Modal
        title="New Reservation"
        open={reservationModalVisible}
        onCancel={() => setReservationModalVisible(false)}
        onOk={() => reservationForm.submit()}
        okText="创建"
        cancelText="取消"
        centered
        width={560}
      >
        <Form form={reservationForm} layout="vertical" onFinish={handleCreateReservation}>
          <Form.Item name="equipment_id" label="设备" rules={[{ required: true, message: '请选择设备' }]}>
            <Select placeholder="选择设备" showSearch optionFilterProp="children">
              {equipmentList.map((eq) => (
                <Option key={eq.id} value={eq.id}>{eq.equipment_id} - {eq.name}</Option>
              ))}
            </Select>
          </Form.Item>
          <Form.Item name="title" label="预约标题" rules={[{ required: true, message: '请输入标题' }]}>
            <Input placeholder="请输入预约标题" />
          </Form.Item>
          <Form.Item name="reserved_by" label="预约人">
            <Input placeholder="请输入预约人" />
          </Form.Item>
          <Row gutter={16}>
            <Col span={12}>
              <Form.Item name="start_time" label="开始时间" rules={[{ required: true, message: '请选择开始时间' }]}>
                <DatePicker showTime className="w-full!" />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item name="end_time" label="结束时间" rules={[{ required: true, message: '请选择结束时间' }]}>
                <DatePicker showTime className="w-full!" />
              </Form.Item>
            </Col>
          </Row>
          <Form.Item name="purpose" label="用途">
            <Input.TextArea rows={2} placeholder="请输入用途" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default InventoryEquipmentPage;
