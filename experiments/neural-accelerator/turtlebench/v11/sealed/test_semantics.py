"""Small constructed programs. These checks never use model weights or outcomes."""
import unittest

from ..meaning import comparison, parse_reference, per_operand


class ProgramContracts(unittest.TestCase):
    def test_signed_scope(self):
        ref = parse_reference("Enl-Dr < Gr")
        other = parse_reference("Enl-Dl < Gr")
        measured = per_operand(ref,other)
        self.assertEqual(measured,dict(requested=[2,1],emitted=[2,1],recovered=[1,1],exact=[False,True]))
        self.assertEqual(per_operand(ref,parse_reference("Enl+Dr < Gr"))["recovered"],[1,1])

    def test_duplicate_terms(self):
        ref = parse_reference("Gw+Ge = Ir")
        claimed = parse_reference("Gw+Gw = Ir")
        self.assertEqual(per_operand(ref,claimed)["recovered"],[1,1])
        reordered = parse_reference("Ge+Gw = Ir")
        self.assertEqual(per_operand(ref,reordered)["exact"],[True,True])

    def test_complement_and_binding(self):
        ref = parse_reference("Inr+Efl >= Gl")
        jobs = ["move front","move back"]
        opposite = parse_reference("Inr+Efl < Gl")
        changed = comparison(ref,opposite,jobs,jobs[::-1])
        self.assertTrue(changed["equivalent"])
        self.assertFalse(changed["predicate_match"])
        self.assertFalse(changed["binding_match"])
        self.assertFalse(comparison(ref,opposite,jobs,jobs)["equivalent"])
        self.assertFalse(comparison(ref,ref,jobs,jobs[::-1])["equivalent"])

    def test_equivalent_sum(self):
        ref = parse_reference("Gn > Il")
        # A partition into left, center and right covers the complete row.
        claimed = parse_reference("Gnl+Gnc+Gnr > Il")
        jobs = ["dig right","dig left"]
        self.assertTrue(comparison(ref,claimed,jobs,jobs)["predicate_match"])
        self.assertEqual(per_operand(ref,claimed)["recovered"],[0,1])


if __name__=="__main__":
    unittest.main()
