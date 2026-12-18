import { useAuth } from '../../contexts/AuthContext';
import AdminDashboard from './AdminDashboard';
import ContractorDashboard from './ContractorDashboard';

export default function DashboardPage() {
  const { isContractor } = useAuth();
  return isContractor ? <ContractorDashboard /> : <AdminDashboard />;
}
