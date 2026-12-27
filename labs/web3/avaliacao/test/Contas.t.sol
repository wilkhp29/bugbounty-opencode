// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {Contas} from "../src/Contas.sol";

contract ContasTest {
    function testCusto() public pure {
        assert(Contas.custo(42000, 15e9) == 630e12);
        assert(Contas.custo(0, 1) == 0);
    }

    function testFuzzCusto(uint64 a, uint64 b) public pure {
        assert(Contas.custo(a, b) == uint256(a) * b);
    }

    function testDistribuir() public pure {
        (uint256 p, uint256 r) = Contas.distribuir(17, 5);
        assert(p == 3 && r == 2);
    }

    function testFuzzDistribuir(uint128 a, uint64 b) public pure {
        if (b == 0) b = 1;
        (uint256 p, uint256 r) = Contas.distribuir(a, b);
        assert(p * b + r == a && r < b);
    }

    function testQuorum() public pure {
        assert(Contas.quorum(2, 5) && !Contas.quorum(2, 6));
        assert(!Contas.quorum(0, 1));
    }

    function testFuzzQuorum(uint128 a, uint128 b) public pure {
        if (b == 0) b = 1;
        assert(Contas.quorum(a, b) == (a >= (uint256(b) * 2 + 4) / 5));
    }

    function testResgate() public pure {
        assert(Contas.resgate(10, 200, 300) == 7);
        assert(Contas.resgate(0, 1, 1) == 0);
        uint128 m = type(uint128).max;
        assert(Contas.resgate(m, m, m) == m);
    }

    function testFuzzResgate(uint128 a, uint128 b, uint128 c) public pure {
        if (c == 0) c = 1;
        uint256 n = uint256(a) * b;
        uint256 q = Contas.resgate(a, b, c);
        assert(q * c >= n && (q == 0 || (q - 1) * c < n));
    }

    function testEscala() public pure {
        assert(Contas.escala(1500000) == 15e17);
    }

    function testFuzzEscala(uint128 a) public pure {
        assert(Contas.escala(a) == uint256(a) * 1e12);
    }
}
