import { Alert } from 'antd';
import { Link } from 'react-router-dom';

/** Frozen domains are kept as data registries, not product surfaces. */
export default function FrozenRegistryBanner() {
  return (
    <Alert
      type="info"
      showIcon
      className="mb-4!"
      message="非医学科学组需求范围"
      description={
        <span>
          本组需求覆盖监察、撰写、竞品与知识库。本模块属于实验室/研发运营登记，保留查询，不按医学科学组需求扩展。
          入口在 <Link to="/settings">设置 → 数据登记</Link>。
        </span>
      }
    />
  );
}
