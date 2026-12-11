import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Alert, Card, Input, List, Skeleton, Tag } from 'antd';
import PageHeader from '../components/PageHeader';
import EmptyState from '../components/EmptyState';
import { useWorkspaceSearch } from '../hooks/useWorkspaceSearch';

export default function GlobalSearchPage() {
  const [query, setQuery] = useState('');
  const { hits, isFetching, incomplete } = useWorkspaceSearch(query);

  return <div className="aikg-page-inner aikg-search-page">
    <PageHeader title="全局搜索" />
    <Input.Search className="mb-4" size="large" placeholder="搜索知识、文献、研究、化合物或病例"
      enterButton="搜索" onSearch={value => setQuery(value.trim())} aria-label="全局搜索" maxLength={100} allowClear />
    {isFetching && <Skeleton active paragraph={{ rows: 6 }} />}
    {incomplete && <Alert className="mb-4" type="warning" message="部分模块暂时无法搜索" />}
    {query && (hits.length ? <Card>
      <List dataSource={hits} rowKey="key" renderItem={hit => <List.Item>
        <List.Item.Meta title={<Link to={hit.path}><Tag>{hit.category}</Tag>{hit.title}</Link>} description={hit.description} />
      </List.Item>} />
    </Card> : !isFetching && <EmptyState description="未找到匹配结果" />)}
  </div>;
}
