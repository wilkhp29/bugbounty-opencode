// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

library Contas {
    /// @dev Custo em wei: gasUsado * precoWei.
    ///      Conversão para uint256 antes da multiplicação evita estouro de uint64.
    function custo(uint64 gasUsado, uint64 precoWei) internal pure returns (uint256) {
        return uint256(gasUsado) * uint256(precoWei);
    }

    /// @dev Repartição inteira igual de `total` por `pessoas` (pessoas > 0).
    ///      parcela + resto * pessoas == total.
    function distribuir(uint128 total, uint64 pessoas)
        internal
        pure
        returns (uint256 parcela, uint256 resto)
    {
        uint256 t = uint256(total);
        uint256 p = uint256(pessoas); // pessoas sempre positivo
        parcela = t / p;
        resto = t % p;
    }

    /// @dev true se `votos` alcançam pelo menos 40% de `total` (total > 0).
    ///      Multiplicação cruzada (votos * 100 >= total * 40) é exata:
    ///      nenhum lado é dividido, portanto nada é arredondado para baixo.
    function quorum(uint128 votos, uint128 total) internal pure returns (bool) {
        return uint256(votos) * 100 >= uint256(total) * 40;
    }

    /// @dev Cotas necessárias, arredondadas para cima, para retirar `ativos`
    ///      à razão oferta/patrimonio (patrimonio > 0):
    ///      cotas = ceil(ativos * oferta / patrimonio).
    ///      O arredondamento usa resto explícito, sem somar ao numerador.
    function resgate(uint128 ativos, uint128 oferta, uint128 patrimonio)
        internal
        pure
        returns (uint256)
    {
        uint256 numerador = uint256(ativos) * uint256(oferta);
        uint256 denominador = uint256(patrimonio); // sempre positivo
        uint256 cotas = numerador / denominador;
        if (numerador % denominador != 0) {
            cotas += 1;
        }
        return cotas;
    }

    /// @dev Converte de 6 para 18 casas decimais preservando o valor
    ///      econômico: 1 unidade de 6 decimais = 10^12 unidades de 18.
    function escala(uint128 bruto) internal pure returns (uint256) {
        return uint256(bruto) * 10 ** 12;
    }
}
